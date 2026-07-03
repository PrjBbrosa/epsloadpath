"""表单组与拓扑块映射测试。"""

from epsloadpath.ui.block_form_map import (
    blocks_for_form_group,
    form_group_for_block,
)


def test_blocks_for_form_group_maps_worm_mesh_to_mesh_and_motor():
    """蜗杆啮合表单组应联动蜗杆啮合块和电机块。"""
    assert set(blocks_for_form_group("worm_mesh")) == {"worm_mesh", "motor"}


def test_blocks_for_form_group_maps_helical_mesh_to_both_pinion_meshes():
    """齿轮齿条啮合表单组应联动输入和助力小齿轮啮合块。"""
    assert set(blocks_for_form_group("helical_mesh")) == {
        "input_pinion_mesh",
        "assist_pinion_mesh",
    }


def test_blocks_for_form_group_maps_support_groups_to_shaft_and_bearings():
    """支撑表单组应包含对应轴和左右轴承。"""
    assert set(blocks_for_form_group("worm_support")) == {
        "worm_shaft",
        "brg_worm_L",
        "brg_worm_R",
    }
    assert set(blocks_for_form_group("wheel_support")) == {
        "wheel_shaft",
        "brg_wheel_L",
        "brg_wheel_R",
    }


def test_form_group_for_block_returns_group_from_transposed_mapping():
    """拓扑块应能反查所属表单组。"""
    assert form_group_for_block("worm_mesh") == "worm_mesh"
    assert form_group_for_block("brg_wheel_R") == "wheel_support"
    assert form_group_for_block("rack") == "dual_extras.rack"
    assert form_group_for_block("input_pinion_mesh") == "helical_mesh"


def test_unknown_form_group_and_block_return_empty_values():
    """未知表单组和拓扑块不应抛错。"""
    assert form_group_for_block("left_tie_rod") is None
    assert blocks_for_form_group("nope") == ()
