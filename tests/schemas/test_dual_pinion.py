"""双小齿轮装配 schema 测试。"""


def test_dual_pinion_input_constructs(minimal_dual_pinion_input):
    assert minimal_dual_pinion_input.driver_input_torque_Nm > 0.0
    assert minimal_dual_pinion_input.assist_pinion.rack_mesh_position_u_mm == 250.0
