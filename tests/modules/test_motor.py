from epsloadpath.modules.motor import MotorBlock
from epsloadpath.core.ports import PhysicalQuantity


def test_motor_block_has_correct_ports():
    motor = MotorBlock()
    assert "torque_Nm" in motor.input_port_names
    assert "output_torque_Nm" in motor.output_port_names


def test_motor_ports_use_torque_and_speed_quantities():
    motor = MotorBlock()
    ports = {port.name: port for port in motor.ports}

    assert ports["torque_Nm"].quantity == PhysicalQuantity.TORQUE
    assert ports["speed_rpm"].quantity == PhysicalQuantity.SPEED
    assert ports["output_torque_Nm"].quantity == PhysicalQuantity.TORQUE
    assert ports["output_speed_rpm"].quantity == PhysicalQuantity.SPEED


def test_motor_outputs_torque():
    motor = MotorBlock()
    result = motor.calculate({"torque_Nm": 10.0, "speed_rpm": 1500.0})
    assert result.outputs["output_torque_Nm"] == 10.0


def test_motor_outputs_speed():
    motor = MotorBlock()
    result = motor.calculate({"torque_Nm": 10.0, "speed_rpm": 1500.0})
    assert result.outputs["output_speed_rpm"] == 1500.0


def test_motor_trace_records_input():
    motor = MotorBlock()
    result = motor.calculate({"torque_Nm": 10.0, "speed_rpm": 1500.0})
    trace_names = [t.name for t in result.trace]
    assert "motor_torque" in trace_names
    assert "motor_speed" in trace_names


def test_motor_assumptions():
    motor = MotorBlock()
    result = motor.calculate({"torque_Nm": 5.0, "speed_rpm": 800.0})
    assert len(result.assumptions) == 1
    assert "直驱" in result.assumptions[0]
