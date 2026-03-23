# Block-Port 模块化架构 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将当前硬编码装配链改造为 block + port 架构，在蜗杆蜗轮层级跑通，每个模块可独立计算、可组装、可追溯。

**Architecture:** 每个计算单元（电机、轴、啮合、轴承）封装为 Block，通过 Port 声明输入输出的物理量类型。Assembly 层读取 Block 和 Connection 定义，按 DAG 拓扑排序后依次执行。当前阶段不做拖拽 UI，用代码定义拓扑。

**Tech Stack:** Python 3.12, Pydantic, 现有 core/schemas/modules 层

---

## 文件结构

```
src/epsloadpath/
  core/
    ports.py              # 新建 — Port, PortDirection, PhysicalQuantity 定义
    block.py              # 新建 — Block 协议、BlockMeta、BlockResult
  modules/
    motor.py              # 新建 — 电机模块（最简单的 block）
    worm_gear.py           # 修改 — 适配 Block 协议
    helical_rack.py        # 修改 — 适配 Block 协议
    shaft.py               # 新建 — 轴模块（封装 shaft_support）
  assemblies/
    shaft_support.py       # 不动 — 保持为内部求解器
    graph.py               # 新建 — DAG 拓扑管理 + 执行器
    stage1.py              # 修改 — 用 graph 重写
tests/
  core/
    test_ports.py          # 新建
    test_block.py          # 新建
  modules/
    test_motor.py          # 新建
    test_shaft.py          # 新建
  assemblies/
    test_graph.py          # 新建
    test_stage1_assembly.py # 修改
```

---

## Task 1: Port 和 Block 核心定义

**Files:**
- Create: `src/epsloadpath/core/ports.py`
- Create: `src/epsloadpath/core/block.py`
- Create: `tests/core/test_ports.py`
- Create: `tests/core/test_block.py`

### 设计说明

Port 是 Block 的接口契约，声明物理量类型和方向。Block 是计算单元的协议。

```
Port 定义:
  - name: 端口名称（如 "torque_in", "shaft_load_out"）
  - direction: IN | OUT
  - quantity: 物理量类型（TORQUE, SHAFT_LOAD, BEARING_REACTION, FORCE_3D, SCALAR）

Block 协议:
  - meta: BlockMeta（名称、版本、描述）
  - ports: list[Port]
  - calculate(inputs: dict[str, Any]) -> BlockResult
```

- [ ] **Step 1: 写 Port 定义的测试**

```python
# tests/core/test_ports.py
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity


def test_port_creation():
    port = Port(name="torque_in", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE)
    assert port.name == "torque_in"
    assert port.direction == PortDirection.IN


def test_ports_are_compatible_when_quantity_matches():
    out_port = Port(name="torque_out", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE)
    in_port = Port(name="torque_in", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE)
    assert out_port.can_connect_to(in_port)


def test_ports_incompatible_when_quantity_differs():
    out_port = Port(name="torque_out", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE)
    in_port = Port(name="load_in", direction=PortDirection.IN, quantity=PhysicalQuantity.SHAFT_LOAD)
    assert not out_port.can_connect_to(in_port)


def test_ports_incompatible_when_both_same_direction():
    p1 = Port(name="a", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE)
    p2 = Port(name="b", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE)
    assert not p1.can_connect_to(p2)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python3 -m pytest tests/core/test_ports.py -v`
Expected: FAIL (ImportError)

- [ ] **Step 3: 实现 ports.py**

```python
# src/epsloadpath/core/ports.py
"""端口契约定义。"""

from enum import StrEnum

from pydantic import BaseModel


class PortDirection(StrEnum):
    """端口方向。"""
    IN = "in"
    OUT = "out"


class PhysicalQuantity(StrEnum):
    """端口传递的物理量类型。"""
    TORQUE = "torque"           # 扭矩 [Nm]
    SHAFT_LOAD = "shaft_load"   # 轴上集中外载 (ShaftLoad)
    BEARING_REACTION = "bearing_reaction"  # 轴承反力
    FORCE_3D = "force_3d"       # 三方向力+弯矩
    SCALAR = "scalar"           # 标量值（转速、效率等）


class Port(BaseModel):
    """模块端口定义。"""

    name: str
    direction: PortDirection
    quantity: PhysicalQuantity

    def can_connect_to(self, other: "Port") -> bool:
        """判断此端口能否连接到另一端口。"""
        if self.direction == other.direction:
            return False
        return self.quantity == other.quantity
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python3 -m pytest tests/core/test_ports.py -v`

- [ ] **Step 5: 写 Block 协议的测试**

```python
# tests/core/test_block.py
from typing import Any

from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity


class DummyBlock(BlockBase):
    """测试用最小 block。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="dummy", version="0.1", description="测试")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="value_in", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="value_out", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        value = inputs["value_in"] * 2
        return BlockResult(
            outputs={"value_out": value},
            assumptions=["测试翻倍"],
            trace=[],
        )


def test_block_has_meta_and_ports():
    block = DummyBlock()
    assert block.meta.name == "dummy"
    assert len(block.ports) == 2


def test_block_calculate_produces_output():
    block = DummyBlock()
    result = block.calculate({"value_in": 5.0})
    assert result.outputs["value_out"] == 10.0


def test_block_get_port_by_name():
    block = DummyBlock()
    port = block.get_port("value_in")
    assert port is not None
    assert port.direction == PortDirection.IN


def test_block_get_port_returns_none_for_missing():
    block = DummyBlock()
    assert block.get_port("nonexistent") is None


def test_block_input_port_names():
    block = DummyBlock()
    assert block.input_port_names == ["value_in"]


def test_block_output_port_names():
    block = DummyBlock()
    assert block.output_port_names == ["value_out"]
```

- [ ] **Step 6: 实现 block.py**

```python
# src/epsloadpath/core/block.py
"""Block 协议和基类定义。"""

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field

from epsloadpath.core.ports import Port, PortDirection
from epsloadpath.core.tracing import TraceStep


class BlockMeta(BaseModel):
    """模块元信息。"""
    name: str
    version: str
    description: str


class BlockResult(BaseModel):
    """Block 计算结果。"""
    outputs: dict[str, Any]
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)


class BlockBase(ABC):
    """计算模块基类。"""

    @property
    @abstractmethod
    def meta(self) -> BlockMeta:
        ...

    @property
    @abstractmethod
    def ports(self) -> list[Port]:
        ...

    @abstractmethod
    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        ...

    def get_port(self, name: str) -> Port | None:
        for port in self.ports:
            if port.name == name:
                return port
        return None

    @property
    def input_port_names(self) -> list[str]:
        return [p.name for p in self.ports if p.direction == PortDirection.IN]

    @property
    def output_port_names(self) -> list[str]:
        return [p.name for p in self.ports if p.direction == PortDirection.OUT]
```

- [ ] **Step 7: 运行测试确认通过**

Run: `python3 -m pytest tests/core/ -v`

- [ ] **Step 8: 提交**

```bash
git add src/epsloadpath/core/ports.py src/epsloadpath/core/block.py tests/core/
git commit -m "feat: add Port and Block core abstractions"
```

---

## Task 2: 电机模块（最简单的 Block）

**Files:**
- Create: `src/epsloadpath/modules/motor.py`
- Create: `tests/modules/test_motor.py`

### 设计说明

电机是最简单的 Block：输入电机参数，输出扭矩。
当前阶段为直驱模型，后续可扩展为 T-n 曲线。

```
输入端口: motor_torque_Nm (SCALAR), motor_speed_rpm (SCALAR)
输出端口: output_torque (TORQUE), shaft_load (SHAFT_LOAD)
```

- [ ] **Step 1: 写测试**

```python
# tests/modules/test_motor.py
import pytest
from epsloadpath.modules.motor import MotorBlock
from epsloadpath.core.ports import PortDirection


def test_motor_block_has_correct_ports():
    motor = MotorBlock()
    assert "torque_Nm" in motor.input_port_names
    assert "output_torque_Nm" in motor.output_port_names


def test_motor_outputs_torque():
    motor = MotorBlock()
    result = motor.calculate({"torque_Nm": 10.0, "speed_rpm": 1500.0})
    assert result.outputs["output_torque_Nm"] == 10.0


def test_motor_trace_records_input():
    motor = MotorBlock()
    result = motor.calculate({"torque_Nm": 10.0, "speed_rpm": 1500.0})
    trace_names = [t.name for t in result.trace]
    assert "motor_torque" in trace_names
```

- [ ] **Step 2: 运行测试确认失败**

- [ ] **Step 3: 实现 motor.py**

```python
# src/epsloadpath/modules/motor.py
"""电机模块。

当前阶段: 直驱模型，输入即输出。
后续扩展: T-n 曲线、效率 map、热限制。
"""

from typing import Any

from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.core.tracing import TraceStep


class MotorBlock(BlockBase):
    """电机 block — 直驱模型。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(
            name="motor",
            version="0.1",
            description="直驱电机，输入扭矩直接输出",
        )

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="speed_rpm", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="output_torque_Nm", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE),
            Port(name="output_speed_rpm", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        torque = inputs["torque_Nm"]
        speed = inputs["speed_rpm"]
        return BlockResult(
            outputs={
                "output_torque_Nm": torque,
                "output_speed_rpm": speed,
            },
            assumptions=["直驱模型，无损耗"],
            trace=[
                TraceStep(name="motor_torque", expression="T_motor", value=torque),
                TraceStep(name="motor_speed", expression="n_motor", value=speed),
            ],
        )
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python3 -m pytest tests/modules/test_motor.py -v`

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/modules/motor.py tests/modules/test_motor.py
git commit -m "feat: add motor block module"
```

---

## Task 3: 轴模块（封装 shaft_support）

**Files:**
- Create: `src/epsloadpath/modules/shaft.py`
- Create: `tests/modules/test_shaft.py`

### 设计说明

轴模块将 `shaft_support.py` 的求解器封装为 Block。
输入: 轴上的载荷列表 + 轴承配置。
输出: 左右轴承反力。

```
输入端口: loads (SHAFT_LOAD 列表), config (轴承配置)
输出端口: left_reaction (BEARING_REACTION), right_reaction (BEARING_REACTION)
```

注意: loads 端口是**可累加的** — 多个上游 block 都可以向同一根轴贡献载荷。
这与普通 port（一对一连接）不同，需要在 graph 执行时处理合并。

- [ ] **Step 1: 写测试**

```python
# tests/modules/test_shaft.py
import pytest
from epsloadpath.modules.shaft import ShaftBlock
from epsloadpath.schemas.inputs import BearingSpec, ShaftLoad, SupportArrangement, TwoBearingSupportConfig


def test_shaft_block_has_correct_ports():
    block = ShaftBlock()
    assert "loads" in block.input_port_names
    assert "support_config" in block.input_port_names
    assert "left_reaction" in block.output_port_names
    assert "right_reaction" in block.output_port_names


def test_shaft_block_solves_single_load():
    block = ShaftBlock()
    config = TwoBearingSupportConfig(
        left_bearing=BearingSpec(name="left", position_x_mm=0.0),
        right_bearing=BearingSpec(name="right", position_x_mm=100.0),
        arrangement=SupportArrangement.LOCATING_FLOATING_LR,
    )
    loads = [
        ShaftLoad(name="mesh", position_x_mm=25.0, force_x_N=100.0, force_y_N=200.0, force_z_N=0.0),
    ]
    result = block.calculate({"loads": loads, "support_config": config})
    left = result.outputs["left_reaction"]
    right = result.outputs["right_reaction"]
    # 轴向: 全部由左轴承承受 (LR 布置)
    assert left.force_x_N == pytest.approx(-100.0)
    assert right.force_x_N == pytest.approx(0.0)
    # 径向 y: ΣM 平衡
    assert left.force_y_N == pytest.approx(-150.0)
    assert right.force_y_N == pytest.approx(-50.0)


def test_shaft_block_residuals_near_zero():
    block = ShaftBlock()
    config = TwoBearingSupportConfig(
        left_bearing=BearingSpec(name="left", position_x_mm=0.0),
        right_bearing=BearingSpec(name="right", position_x_mm=100.0),
        arrangement=SupportArrangement.LOCATING_FLOATING_LR,
    )
    loads = [
        ShaftLoad(name="mesh", position_x_mm=50.0, force_x_N=0.0, force_y_N=500.0, force_z_N=300.0,
                  moment_y_Nmm=1000.0),
    ]
    result = block.calculate({"loads": loads, "support_config": config})
    checks = result.outputs["checks"]
    for key, val in checks.items():
        assert val == pytest.approx(0.0, abs=1e-6), f"{key} 残差不为零: {val}"
```

- [ ] **Step 2: 运行测试确认失败**

- [ ] **Step 3: 实现 shaft.py**

```python
# src/epsloadpath/modules/shaft.py
"""轴模块 — 两轴承支承静力平衡。

将 shaft_support 求解器封装为 Block。
轴本身不做计算变换，只汇集载荷并求解轴承反力。
"""

from typing import Any

from epsloadpath.assemblies.shaft_support import solve_two_bearing_support
from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.schemas.inputs import ShaftLoad, TwoBearingSupportConfig


class ShaftBlock(BlockBase):
    """轴 block — 接收载荷，求解轴承反力。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(
            name="shaft",
            version="0.1",
            description="两轴承支承轴系静力平衡求解",
        )

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="loads", direction=PortDirection.IN, quantity=PhysicalQuantity.SHAFT_LOAD),
            Port(name="support_config", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="left_reaction", direction=PortDirection.OUT, quantity=PhysicalQuantity.BEARING_REACTION),
            Port(name="right_reaction", direction=PortDirection.OUT, quantity=PhysicalQuantity.BEARING_REACTION),
            Port(name="checks", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        loads: list[ShaftLoad] = inputs["loads"]
        config: TwoBearingSupportConfig = inputs["support_config"]

        support_result = solve_two_bearing_support(
            left_bearing=config.left_bearing,
            right_bearing=config.right_bearing,
            arrangement=config.arrangement,
            loads=loads,
        )

        return BlockResult(
            outputs={
                "left_reaction": support_result.left_reaction,
                "right_reaction": support_result.right_reaction,
                "checks": support_result.checks,
            },
            assumptions=support_result.assumptions,
            trace=support_result.trace,
        )
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python3 -m pytest tests/modules/test_shaft.py -v`

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/modules/shaft.py tests/modules/test_shaft.py
git commit -m "feat: add shaft block module wrapping support solver"
```

---

## Task 4: 蜗杆蜗轮啮合适配为 Block

**Files:**
- Create: `src/epsloadpath/modules/worm_gear_block.py`
- Create: `tests/modules/test_worm_gear_block.py`
- Keep: `src/epsloadpath/modules/worm_gear.py` (原函数保留，block 层调用它)

### 设计说明

不重写计算逻辑，而是创建一个 Block 包装层调用现有 `calculate_worm_gear_mesh`。
这样原有函数和测试不受影响。

```
输入端口: input_torque_Nm (TORQUE), params (SCALAR，包含几何参数)
输出端口:
  output_torque_Nm (TORQUE) — 传给下游蜗轮轴
  worm_shaft_load (SHAFT_LOAD) — 传给蜗杆轴 block
  wheel_shaft_load (SHAFT_LOAD) — 传给蜗轮轴 block
```

- [ ] **Step 1: 写测试**

```python
# tests/modules/test_worm_gear_block.py
import pytest
from epsloadpath.modules.worm_gear_block import WormGearMeshBlock


def test_worm_gear_block_has_correct_ports():
    block = WormGearMeshBlock()
    assert "input_torque_Nm" in block.input_port_names
    assert "output_torque_Nm" in block.output_port_names
    assert "worm_shaft_load" in block.output_port_names
    assert "wheel_shaft_load" in block.output_port_names


def test_worm_gear_block_calculates_correctly():
    block = WormGearMeshBlock()
    result = block.calculate({
        "input_torque_Nm": 10.0,
        "params": {
            "worm_pitch_diameter_mm": 20.0,
            "wheel_pitch_diameter_mm": 100.0,
            "lead_angle_deg": 15.0,
            "normal_pressure_angle_deg": 20.0,
            "mesh_efficiency": 0.8,
            "worm_mesh_position_x_mm": 50.0,
            "wheel_mesh_position_x_mm": 10.0,
        },
    })
    # 功率平衡验证
    import math
    i = 100.0 / (20.0 * math.tan(math.radians(15.0)))
    expected_torque = 10.0 * i * 0.8
    assert result.outputs["output_torque_Nm"] == pytest.approx(expected_torque, rel=1e-6)
    # worm_shaft_load 和 wheel_shaft_load 都应是 ShaftLoad
    assert result.outputs["worm_shaft_load"].force_y_N == pytest.approx(1000.0)  # Ft1 = 2*10/0.02


def test_worm_gear_block_trace_not_empty():
    block = WormGearMeshBlock()
    result = block.calculate({
        "input_torque_Nm": 10.0,
        "params": {
            "worm_pitch_diameter_mm": 20.0,
            "wheel_pitch_diameter_mm": 100.0,
            "lead_angle_deg": 15.0,
            "normal_pressure_angle_deg": 20.0,
            "mesh_efficiency": 0.8,
            "worm_mesh_position_x_mm": 50.0,
            "wheel_mesh_position_x_mm": 10.0,
        },
    })
    assert len(result.trace) > 0
```

- [ ] **Step 2: 运行测试确认失败**

- [ ] **Step 3: 实现 worm_gear_block.py**

```python
# src/epsloadpath/modules/worm_gear_block.py
"""蜗杆蜗轮啮合 Block 包装。

将 calculate_worm_gear_mesh 封装为 Block 协议。
计算逻辑不变，只做接口适配。
"""

from typing import Any

from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.modules.worm_gear import calculate_worm_gear_mesh
from epsloadpath.schemas.inputs import WormGearMeshInput


class WormGearMeshBlock(BlockBase):
    """蜗杆蜗轮啮合 block。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(
            name="worm_gear_mesh",
            version="0.2",
            description="DIN 3996 蜗杆蜗轮啮合力分解",
        )

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="input_torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE),
            Port(name="params", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="output_torque_Nm", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE),
            Port(name="worm_shaft_load", direction=PortDirection.OUT, quantity=PhysicalQuantity.SHAFT_LOAD),
            Port(name="wheel_shaft_load", direction=PortDirection.OUT, quantity=PhysicalQuantity.SHAFT_LOAD),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        torque = inputs["input_torque_Nm"]
        params = inputs["params"]

        mesh_input = WormGearMeshInput(
            torque_input_Nm=torque,
            **params,
        )
        mesh_result = calculate_worm_gear_mesh(mesh_input)

        return BlockResult(
            outputs={
                "output_torque_Nm": mesh_result.output_torque_Nm,
                "worm_shaft_load": mesh_result.worm_load,
                "wheel_shaft_load": mesh_result.wheel_load,
            },
            assumptions=mesh_result.assumptions,
            trace=mesh_result.trace,
        )
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python3 -m pytest tests/modules/test_worm_gear_block.py -v`

- [ ] **Step 5: 同样为 helical_rack 创建 block 包装**

```python
# src/epsloadpath/modules/helical_rack_block.py
"""斜齿轮齿条 Block 包装。"""

from typing import Any

from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.modules.helical_rack import calculate_helical_pinion_rack_mesh
from epsloadpath.schemas.inputs import HelicalPinionRackInput


class HelicalRackBlock(BlockBase):
    """斜齿轮齿条 block。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(
            name="helical_rack_mesh",
            version="0.2",
            description="ISO 21771 斜齿轮齿条啮合力分解",
        )

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="input_torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE),
            Port(name="params", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="rack_force_N", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
            Port(name="shaft_load", direction=PortDirection.OUT, quantity=PhysicalQuantity.SHAFT_LOAD),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        torque = inputs["input_torque_Nm"]
        params = inputs["params"]

        mesh_input = HelicalPinionRackInput(
            torque_input_Nm=torque,
            **params,
        )
        mesh_result = calculate_helical_pinion_rack_mesh(mesh_input)

        return BlockResult(
            outputs={
                "rack_force_N": mesh_result.rack_force_N,
                "shaft_load": mesh_result.shaft_load,
            },
            assumptions=mesh_result.assumptions,
            trace=mesh_result.trace,
        )
```

- [ ] **Step 6: 提交**

```bash
git add src/epsloadpath/modules/worm_gear_block.py src/epsloadpath/modules/helical_rack_block.py \
        tests/modules/test_worm_gear_block.py
git commit -m "feat: add Block wrappers for worm_gear and helical_rack"
```

---

## Task 5: DAG 拓扑管理 + 执行器

**Files:**
- Create: `src/epsloadpath/assemblies/graph.py`
- Create: `tests/assemblies/test_graph.py`

### 设计说明

Graph 管理 block 实例和 connection 定义，执行时按拓扑排序依次计算。

```python
Connection(from_block="motor", from_port="output_torque_Nm",
           to_block="worm_mesh", to_port="input_torque_Nm")
```

特殊处理: 多个输出连到同一个 `loads` 端口时自动合并为列表。

- [ ] **Step 1: 写测试**

```python
# tests/assemblies/test_graph.py
import pytest
from epsloadpath.assemblies.graph import AssemblyGraph, Connection


def test_graph_detects_cycle():
    """有环拓扑应报错。"""
    graph = AssemblyGraph()
    # 需要用 DummyBlock 模拟
    # ... 具体测试待实现


def test_graph_executes_linear_chain():
    """线性链: A → B → C 按拓扑序执行。"""
    # 用 DummyBlock 构建 A→B→C
    # 验证执行顺序和数据传递
    # ... 具体测试待实现


def test_graph_merges_multiple_loads_to_shaft():
    """多个 block 输出 SHAFT_LOAD 到同一个轴的 loads 端口时自动合并。"""
    # ... 具体测试待实现
```

- [ ] **Step 2: 实现 graph.py**

```python
# src/epsloadpath/assemblies/graph.py
"""DAG 拓扑管理和执行器。"""

from typing import Any

from pydantic import BaseModel

from epsloadpath.core.block import BlockBase, BlockResult


class Connection(BaseModel):
    """Block 间的连接定义。"""
    from_block: str
    from_port: str
    to_block: str
    to_port: str
    merge_as_list: bool = False  # True 时多个连接合并为列表


class AssemblyGraph:
    """DAG 装配图。"""

    def __init__(self) -> None:
        self._blocks: dict[str, BlockBase] = {}
        self._connections: list[Connection] = []
        self._static_inputs: dict[str, dict[str, Any]] = {}

    def add_block(self, block_id: str, block: BlockBase) -> None:
        self._blocks[block_id] = block

    def add_connection(self, connection: Connection) -> None:
        self._connections.append(connection)

    def set_input(self, block_id: str, port_name: str, value: Any) -> None:
        """设置静态输入（不来自其他 block 的值）。"""
        self._static_inputs.setdefault(block_id, {})[port_name] = value

    def execute(self) -> dict[str, BlockResult]:
        """按拓扑排序执行所有 block，返回每个 block 的结果。"""
        order = self._topological_sort()
        results: dict[str, BlockResult] = {}

        for block_id in order:
            block = self._blocks[block_id]
            inputs = dict(self._static_inputs.get(block_id, {}))

            # 从已执行的上游 block 获取输入
            for conn in self._connections:
                if conn.to_block == block_id:
                    upstream_result = results[conn.from_block]
                    value = upstream_result.outputs[conn.from_port]
                    if conn.merge_as_list:
                        inputs.setdefault(conn.to_port, []).append(value)
                    else:
                        inputs[conn.to_port] = value

            results[block_id] = block.calculate(inputs)

        return results

    def _topological_sort(self) -> list[str]:
        """Kahn 算法拓扑排序。"""
        in_degree: dict[str, int] = {bid: 0 for bid in self._blocks}
        for conn in self._connections:
            in_degree[conn.to_block] += 1

        queue = [bid for bid, deg in in_degree.items() if deg == 0]
        order: list[str] = []

        while queue:
            node = queue.pop(0)
            order.append(node)
            for conn in self._connections:
                if conn.from_block == node:
                    in_degree[conn.to_block] -= 1
                    if in_degree[conn.to_block] == 0:
                        queue.append(conn.to_block)

        if len(order) != len(self._blocks):
            raise ValueError("拓扑中存在环，无法执行")

        return order
```

- [ ] **Step 3: 运行测试确认通过**

- [ ] **Step 4: 提交**

```bash
git add src/epsloadpath/assemblies/graph.py tests/assemblies/test_graph.py
git commit -m "feat: add DAG assembly graph with topological executor"
```

---

## Task 6: 用 Graph 重新组装 Stage1

**Files:**
- Create: `src/epsloadpath/assemblies/stage1_graph.py`
- Create: `tests/assemblies/test_stage1_graph.py`
- Keep: `src/epsloadpath/assemblies/stage1.py` (旧版保留兼容)

### 设计说明

用 Graph API 组装当前的 EPS 传动链:

```
motor → worm_mesh → helical_rack
                  ↘ worm_shaft (loads: worm_mesh.worm_shaft_load)
                  ↘ wheel_shaft (loads: worm_mesh.wheel_shaft_load + helical_rack.shaft_load)
```

输出到齿条位置的三方向力和弯矩从 helical_rack.shaft_load 读取。

- [ ] **Step 1: 写端到端测试**

```python
# tests/assemblies/test_stage1_graph.py
import math
import pytest
from epsloadpath.assemblies.stage1_graph import build_stage1_graph


def test_stage1_graph_produces_rack_force():
    """端到端: 电机扭矩 → 蜗杆蜗轮 → 齿条推力。"""
    results = build_stage1_graph(
        motor_torque_Nm=10.0,
        motor_speed_rpm=1500.0,
    )
    helical_result = results["helical_rack"]
    assert helical_result.outputs["rack_force_N"] > 0
    # 齿条啮合点的载荷应包含力和弯矩
    shaft_load = helical_result.outputs["shaft_load"]
    assert shaft_load.force_y_N != 0  # 切向力
    assert shaft_load.moment_y_Nmm != 0  # 附加弯矩


def test_stage1_graph_all_shaft_residuals_zero():
    """所有轴的力矩残差应为零。"""
    results = build_stage1_graph(motor_torque_Nm=10.0, motor_speed_rpm=1500.0)
    for shaft_id in ("worm_shaft", "wheel_shaft"):
        checks = results[shaft_id].outputs["checks"]
        for key, val in checks.items():
            assert val == pytest.approx(0.0, abs=1e-6), f"{shaft_id}.{key} = {val}"


def test_stage1_graph_power_balance():
    """功率平衡: T_wheel = T_motor × i × η。"""
    results = build_stage1_graph(motor_torque_Nm=10.0, motor_speed_rpm=1500.0)
    T_out = results["worm_mesh"].outputs["output_torque_Nm"]
    i = 100.0 / (20.0 * math.tan(math.radians(15.0)))
    assert T_out == pytest.approx(10.0 * i * 0.8, rel=1e-6)
```

- [ ] **Step 2: 实现 stage1_graph.py**

```python
# src/epsloadpath/assemblies/stage1_graph.py
"""Stage1 传动链 — Graph 版本。

拓扑:
  motor → worm_mesh → helical_rack
                    ↘ worm_shaft
                    ↘ wheel_shaft (接收 worm_mesh.wheel_load + helical_rack.shaft_load)
"""

from typing import Any

from epsloadpath.assemblies.graph import AssemblyGraph, Connection
from epsloadpath.core.block import BlockResult
from epsloadpath.modules.motor import MotorBlock
from epsloadpath.modules.worm_gear_block import WormGearMeshBlock
from epsloadpath.modules.helical_rack_block import HelicalRackBlock
from epsloadpath.modules.shaft import ShaftBlock
from epsloadpath.schemas.inputs import (
    BearingSpec,
    SupportArrangement,
    TwoBearingSupportConfig,
)


def build_stage1_graph(
    motor_torque_Nm: float = 10.0,
    motor_speed_rpm: float = 1500.0,
) -> dict[str, BlockResult]:
    """构建并执行 Stage1 传动链 graph。"""
    graph = AssemblyGraph()

    # 注册 blocks
    graph.add_block("motor", MotorBlock())
    graph.add_block("worm_mesh", WormGearMeshBlock())
    graph.add_block("helical_rack", HelicalRackBlock())
    graph.add_block("worm_shaft", ShaftBlock())
    graph.add_block("wheel_shaft", ShaftBlock())

    # 静态输入
    graph.set_input("motor", "torque_Nm", motor_torque_Nm)
    graph.set_input("motor", "speed_rpm", motor_speed_rpm)

    graph.set_input("worm_mesh", "params", {
        "worm_pitch_diameter_mm": 20.0,
        "wheel_pitch_diameter_mm": 100.0,
        "lead_angle_deg": 15.0,
        "normal_pressure_angle_deg": 20.0,
        "mesh_efficiency": 0.8,
        "worm_mesh_position_x_mm": 50.0,
        "wheel_mesh_position_x_mm": 10.0,
    })

    graph.set_input("helical_rack", "params", {
        "pinion_pitch_diameter_mm": 50.0,
        "helix_angle_deg": 20.0,
        "transverse_pressure_angle_deg": 25.0,
        "mesh_efficiency": 0.9,
        "mesh_position_x_mm": 90.0,
    })

    graph.set_input("worm_shaft", "support_config", TwoBearingSupportConfig(
        left_bearing=BearingSpec(name="worm_left", position_x_mm=0.0),
        right_bearing=BearingSpec(name="worm_right", position_x_mm=100.0),
        arrangement=SupportArrangement.LOCATING_FLOATING_RL,
    ))

    graph.set_input("wheel_shaft", "support_config", TwoBearingSupportConfig(
        left_bearing=BearingSpec(name="wheel_left", position_x_mm=30.0),
        right_bearing=BearingSpec(name="wheel_right", position_x_mm=120.0),
        arrangement=SupportArrangement.LOCATING_FLOATING_LR,
    ))

    # 连接
    graph.add_connection(Connection(
        from_block="motor", from_port="output_torque_Nm",
        to_block="worm_mesh", to_port="input_torque_Nm",
    ))
    graph.add_connection(Connection(
        from_block="worm_mesh", from_port="output_torque_Nm",
        to_block="helical_rack", to_port="input_torque_Nm",
    ))
    # 蜗杆轴载荷
    graph.add_connection(Connection(
        from_block="worm_mesh", from_port="worm_shaft_load",
        to_block="worm_shaft", to_port="loads",
        merge_as_list=True,
    ))
    # 蜗轮轴载荷（来自蜗轮啮合 + 齿条啮合）
    graph.add_connection(Connection(
        from_block="worm_mesh", from_port="wheel_shaft_load",
        to_block="wheel_shaft", to_port="loads",
        merge_as_list=True,
    ))
    graph.add_connection(Connection(
        from_block="helical_rack", from_port="shaft_load",
        to_block="wheel_shaft", to_port="loads",
        merge_as_list=True,
    ))

    return graph.execute()
```

- [ ] **Step 3: 运行测试确认通过**

Run: `python3 -m pytest tests/assemblies/test_stage1_graph.py -v`

- [ ] **Step 4: 运行全部测试确认无回归**

Run: `python3 -m pytest tests/ -v`

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/assemblies/stage1_graph.py tests/assemblies/test_stage1_graph.py
git commit -m "feat: add graph-based Stage1 assembly with motor block"
```

---

## 验收标准

完成后应能通过以下验证:

1. `python3 -m pytest tests/ -v` — 全部通过（新旧测试并存）
2. `build_stage1_graph(motor_torque_Nm=10.0)` 返回完整结果，包括:
   - 电机输出扭矩
   - 蜗轮输出扭矩（功率平衡通过）
   - 蜗杆轴两轴承反力（残差为零）
   - 蜗轮轴两轴承反力（残差为零）
   - 齿条啮合点三方向力 + 弯矩
3. 旧的 `calculate_stage1_assembly()` 仍然正常工作（兼容）
4. 每个 block 可独立实例化和测试
