from epsloadpath.schemas.inputs import SupportArrangement
from epsloadpath.schemas.shaft_geometry import PointType
from epsloadpath.ui.presets import build_default_dual_pinion_extras, build_default_stage1_input
from epsloadpath.ui.shaft_layout_map import build_shaft_layout


def _defaults():
    return build_default_stage1_input(), build_default_dual_pinion_extras()


def test_non_shaft_block_returns_none():
    stage1, extras = _defaults()

    assert build_shaft_layout("worm_mesh", stage1, extras) is None
    assert build_shaft_layout("rack", stage1, extras) is None


def test_worm_shaft_layout_has_two_bearings_and_mesh():
    stage1, extras = _defaults()

    layout = build_shaft_layout("worm_shaft", stage1, extras)

    assert layout is not None
    types = sorted(point.point_type for point in layout.points)
    assert PointType.MESH_LOAD in types
    bearing_types = [point.point_type for point in layout.points if point.point_type != PointType.MESH_LOAD]
    assert len(bearing_types) == 2
    assert PointType.BEARING_FIXED in bearing_types
    assert PointType.BEARING_FLOATING in bearing_types
    xs = [point.position_x_mm for point in layout.points]
    assert stage1.worm_support.left_bearing.position_x_mm in xs
    assert stage1.worm_support.right_bearing.position_x_mm in xs
    assert stage1.worm_mesh.worm_mesh_position_x_mm in xs


def test_worm_shaft_arrangement_lr_left_is_fixed():
    stage1, extras = _defaults()
    stage1.worm_support.arrangement = SupportArrangement.LOCATING_FLOATING_LR

    layout = build_shaft_layout("worm_shaft", stage1, extras)

    assert layout is not None
    left_x = stage1.worm_support.left_bearing.position_x_mm
    left_pt = next(
        point for point in layout.points if point.position_x_mm == left_x and point.point_type != PointType.MESH_LOAD
    )
    assert left_pt.point_type == PointType.BEARING_FIXED


def test_wheel_shaft_layout_uses_wheel_mesh_position():
    stage1, extras = _defaults()

    layout = build_shaft_layout("wheel_shaft", stage1, extras)

    assert layout is not None
    xs = [point.position_x_mm for point in layout.points]
    assert stage1.worm_mesh.wheel_mesh_position_x_mm in xs


def test_input_pinion_shaft_has_bearings_only():
    stage1, extras = _defaults()

    layout = build_shaft_layout("input_pinion_shaft", stage1, extras)

    assert layout is not None
    assert all(point.point_type != PointType.MESH_LOAD for point in layout.points)
    assert len(layout.points) == 2
