"""表单组与拓扑块的展示联动映射。"""

FORM_GROUP_TO_BLOCKS: dict[str, tuple[str, ...]] = {
    "worm_mesh": ("worm_mesh", "motor"),
    "helical_mesh": ("input_pinion_mesh", "assist_pinion_mesh"),
    "worm_support": ("worm_shaft", "brg_worm_L", "brg_worm_R"),
    "wheel_support": ("wheel_shaft", "brg_wheel_L", "brg_wheel_R"),
    "dual_extras.input_pinion_support": (
        "input_pinion_shaft",
        "input_brg_upper",
        "input_brg_lower",
    ),
    "dual_extras.rack": ("rack",),
    "dual_extras.driver_input_torque_Nm": ("driver_input",),
}

_BLOCK_TO_FORM_GROUP: dict[str, str] = {
    block_id: group_key
    for group_key, block_ids in FORM_GROUP_TO_BLOCKS.items()
    for block_id in block_ids
}


def blocks_for_form_group(group_key: str) -> tuple[str, ...]:
    """返回表单组需要联动高亮的拓扑块。"""
    return FORM_GROUP_TO_BLOCKS.get(group_key, ())


def form_group_for_block(block_id: str) -> str | None:
    """返回拓扑块所属的表单组；未知块返回 None。"""
    return _BLOCK_TO_FORM_GROUP.get(block_id)
