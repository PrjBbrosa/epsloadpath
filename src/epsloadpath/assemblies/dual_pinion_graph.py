"""双小齿轮共享齿条装配图。

拓扑包含驾驶员输入小齿轮路径和电机助力蜗杆-小齿轮路径，两路
`rack_load` 汇入同一个 RackBlock。
"""

from epsloadpath.assemblies.graph import AssemblyGraph, Connection
from epsloadpath.core.block import BlockResult
from epsloadpath.modules.helical_rack_block import HelicalRackBlock
from epsloadpath.modules.motor import MotorBlock
from epsloadpath.modules.rack import RackBlock
from epsloadpath.modules.shaft import ShaftBlock
from epsloadpath.modules.worm_gear_block import WormGearMeshBlock
from epsloadpath.schemas.dual_pinion import DualPinionInput


def build_dual_pinion_graph(input_data: DualPinionInput) -> dict[str, BlockResult]:
    """构建并执行双小齿轮共享齿条装配图。"""
    graph = _build_dual_pinion_graph_structure()
    _set_static_inputs(graph, input_data)
    return graph.execute()


def _build_dual_pinion_graph_structure() -> AssemblyGraph:
    """构建双小齿轮 graph 结构，不填静态输入。"""
    graph = AssemblyGraph()

    graph.add_block("driver_input", MotorBlock())
    graph.add_block("input_pinion_mesh", HelicalRackBlock())
    graph.add_block("input_pinion_shaft", ShaftBlock())
    graph.add_block("motor", MotorBlock())
    graph.add_block("worm_mesh", WormGearMeshBlock())
    graph.add_block("worm_shaft", ShaftBlock())
    graph.add_block("wheel_shaft", ShaftBlock())
    graph.add_block("assist_pinion_mesh", HelicalRackBlock())
    graph.add_block("rack", RackBlock())

    graph.add_connection(Connection(
        from_block="driver_input", from_port="output_torque_Nm",
        to_block="input_pinion_mesh", to_port="input_torque_Nm",
    ))
    graph.add_connection(Connection(
        from_block="input_pinion_mesh", from_port="shaft_load",
        to_block="input_pinion_shaft", to_port="loads",
        merge_as_list=True,
    ))
    graph.add_connection(Connection(
        from_block="input_pinion_mesh", from_port="rack_load",
        to_block="rack", to_port="loads",
        merge_as_list=True,
    ))

    graph.add_connection(Connection(
        from_block="motor", from_port="output_torque_Nm",
        to_block="worm_mesh", to_port="input_torque_Nm",
    ))
    graph.add_connection(Connection(
        from_block="worm_mesh", from_port="output_torque_Nm",
        to_block="assist_pinion_mesh", to_port="input_torque_Nm",
    ))
    graph.add_connection(Connection(
        from_block="worm_mesh", from_port="worm_shaft_load",
        to_block="worm_shaft", to_port="loads",
        merge_as_list=True,
    ))
    graph.add_connection(Connection(
        from_block="worm_mesh", from_port="wheel_shaft_load",
        to_block="wheel_shaft", to_port="loads",
        merge_as_list=True,
    ))
    graph.add_connection(Connection(
        from_block="assist_pinion_mesh", from_port="shaft_load",
        to_block="wheel_shaft", to_port="loads",
        merge_as_list=True,
    ))
    graph.add_connection(Connection(
        from_block="assist_pinion_mesh", from_port="rack_load",
        to_block="rack", to_port="loads",
        merge_as_list=True,
    ))

    return graph


def _set_static_inputs(graph: AssemblyGraph, input_data: DualPinionInput) -> None:
    """把 DualPinionInput 写入 graph 静态输入。"""
    graph.set_input("driver_input", "torque_Nm", input_data.driver_input_torque_Nm)
    graph.set_input("driver_input", "speed_rpm", 0.0)
    graph.set_input("input_pinion_mesh", "params", _mesh_params_without_torque(input_data.input_pinion))
    graph.set_input("input_pinion_shaft", "support_config", input_data.input_pinion_support)

    graph.set_input("motor", "torque_Nm", input_data.motor_torque_Nm)
    graph.set_input("motor", "speed_rpm", input_data.motor_speed_rpm)
    graph.set_input("worm_mesh", "params", _mesh_params_without_torque(input_data.worm_mesh))
    graph.set_input("worm_shaft", "support_config", input_data.worm_support)
    graph.set_input("assist_pinion_mesh", "params", _mesh_params_without_torque(input_data.assist_pinion))
    graph.set_input("wheel_shaft", "support_config", input_data.wheel_support)
    graph.set_input("rack", "config", input_data.rack.model_dump(mode="json"))


def _mesh_params_without_torque(mesh_input) -> dict:
    """Block 由连线注入扭矩，params 中需剔除 torque_input_Nm。"""
    params = mesh_input.model_dump(mode="json")
    params.pop("torque_input_Nm", None)
    return params
