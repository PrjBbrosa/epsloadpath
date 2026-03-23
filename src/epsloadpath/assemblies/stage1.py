"""首版显式装配链。"""

from epsloadpath.assemblies.shaft_support import solve_two_bearing_support
from epsloadpath.core.tracing import TraceStep
from epsloadpath.modules.helical_rack import calculate_helical_pinion_rack_mesh
from epsloadpath.modules.worm_gear import calculate_worm_gear_mesh
from epsloadpath.schemas.inputs import Stage1Input
from epsloadpath.schemas.outputs import Stage1Result


def calculate_stage1_assembly(input_data: Stage1Input) -> Stage1Result:
    """按固定顺序执行首版传动链计算。"""
    worm_mesh_result = calculate_worm_gear_mesh(input_data.worm_mesh)
    helical_mesh_input = input_data.helical_mesh.model_copy(
        update={"torque_input_Nm": worm_mesh_result.output_torque_Nm}
    )
    helical_mesh_result = calculate_helical_pinion_rack_mesh(helical_mesh_input)

    worm_support_result = solve_two_bearing_support(
        left_bearing=input_data.worm_support.left_bearing,
        right_bearing=input_data.worm_support.right_bearing,
        arrangement=input_data.worm_support.arrangement,
        loads=[worm_mesh_result.worm_load],
    )
    wheel_support_result = solve_two_bearing_support(
        left_bearing=input_data.wheel_support.left_bearing,
        right_bearing=input_data.wheel_support.right_bearing,
        arrangement=input_data.wheel_support.arrangement,
        loads=[worm_mesh_result.wheel_load, helical_mesh_result.shaft_load],
    )

    return Stage1Result(
        worm_mesh=worm_mesh_result,
        helical_mesh=helical_mesh_result,
        worm_support=worm_support_result,
        wheel_support=wheel_support_result,
        assumptions=["单工况静态点", "蜗轮轴左定位右浮动"],
        trace=[
            TraceStep(name="worm_output_torque", expression="来自 worm_gear_mesh", value=worm_mesh_result.output_torque_Nm),
            TraceStep(name="rack_force", expression="来自 helical_pinion_rack_mesh", value=helical_mesh_result.rack_force_N),
        ],
    )
