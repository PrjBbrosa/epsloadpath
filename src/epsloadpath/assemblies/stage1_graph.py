"""Stage1 传动链 — Graph 版本。

拓扑:
  motor → worm_mesh → helical_rack
                    ↘ worm_shaft
                    ↘ wheel_shaft (接收 worm_mesh.wheel_load + helical_rack.shaft_load)
"""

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


def _build_stage1_graph_structure() -> AssemblyGraph:
    """构建 Stage1 graph 结构（block + 连接），不填静态输入。"""
    graph = AssemblyGraph()

    graph.add_block("motor", MotorBlock())
    graph.add_block("worm_mesh", WormGearMeshBlock())
    graph.add_block("helical_rack", HelicalRackBlock())
    graph.add_block("worm_shaft", ShaftBlock())
    graph.add_block("wheel_shaft", ShaftBlock())

    # 连接: 电机 → 蜗杆蜗轮
    graph.add_connection(Connection(
        from_block="motor", from_port="output_torque_Nm",
        to_block="worm_mesh", to_port="input_torque_Nm",
    ))
    # 连接: 蜗杆蜗轮 → 齿条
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

    return graph


def build_stage1_graph(
    motor_torque_Nm: float = 10.0,
    motor_speed_rpm: float = 1500.0,
) -> dict[str, BlockResult]:
    """构建并执行 Stage1 传动链 graph。"""
    graph = _build_stage1_graph_structure()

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

    return graph.execute()
