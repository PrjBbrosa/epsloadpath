import pytest
from epsloadpath.modules.shaft import ShaftBlock
from epsloadpath.core.ports import PhysicalQuantity
from epsloadpath.schemas.inputs import BearingSpec, ShaftLoad, SupportArrangement, TwoBearingSupportConfig


def test_shaft_block_has_correct_ports():
    block = ShaftBlock()
    assert "loads" in block.input_port_names
    assert "support_config" in block.input_port_names
    assert "left_reaction" in block.output_port_names
    assert "right_reaction" in block.output_port_names


def test_shaft_ports_use_config_and_diagnostic_quantities():
    block = ShaftBlock()
    ports = {port.name: port for port in block.ports}

    assert ports["loads"].quantity == PhysicalQuantity.SHAFT_LOAD
    assert ports["support_config"].quantity == PhysicalQuantity.CONFIG
    assert ports["left_reaction"].quantity == PhysicalQuantity.BEARING_REACTION
    assert ports["right_reaction"].quantity == PhysicalQuantity.BEARING_REACTION
    assert ports["checks"].quantity == PhysicalQuantity.DIAGNOSTIC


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
    assert left.force_x_N == pytest.approx(-100.0)
    assert right.force_x_N == pytest.approx(0.0)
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
