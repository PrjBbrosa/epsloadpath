"""耦合块基类测试。"""

from epsloadpath.core.coupling import CouplingBlock
from epsloadpath.modules.helical_rack_block import HelicalRackBlock
from epsloadpath.modules.worm_gear_block import WormGearMeshBlock


def test_worm_is_coupling_with_two_body_loads():
    block = WormGearMeshBlock()

    assert isinstance(block, CouplingBlock)
    assert set(block.body_load_port_names) == {"worm_shaft_load", "wheel_shaft_load"}


def test_helical_is_coupling():
    block = HelicalRackBlock()

    assert isinstance(block, CouplingBlock)
    assert "shaft_load" in block.body_load_port_names
