"""轴承数据库加载器测试。"""

import pytest
from pydantic import ValidationError

from epsloadpath.data.bearings.loader import interpolate_e_Y, load_bearing
from epsloadpath.schemas.bearing_data import BearingData


def test_load_known_bearing():
    data = load_bearing("_test_ball")

    assert data.C_dynamic_N == 10000
    assert data.type == "ball"
    assert data.review_status


def test_missing_bearing_raises():
    with pytest.raises(Exception):
        load_bearing("does_not_exist")


def test_interpolation_midpoint():
    data = load_bearing("_test_ball")

    e, Y = interpolate_e_Y(data, 0.30)

    assert e == pytest.approx(0.35)
    assert Y == pytest.approx(1.25)


def test_interpolation_clamps_below_and_above():
    data = load_bearing("_test_ball")

    e_lo, Y_lo = interpolate_e_Y(data, 0.01)
    e_hi, Y_hi = interpolate_e_Y(data, 5.0)

    assert (e_lo, Y_lo) == pytest.approx((0.30, 1.5))
    assert (e_hi, Y_hi) == pytest.approx((0.40, 1.0))


def test_single_point_table_returns_that_point():
    data = load_bearing("NU205")

    assert interpolate_e_Y(data, 0.5) == pytest.approx((10.0, 0.0))


def test_empty_table_raises_clear_error():
    data = load_bearing("_test_ball").model_copy(update={"e_Y_table": []})

    with pytest.raises(ValueError, match="e_Y_table"):
        interpolate_e_Y(data, 0.1)


def test_nu205_declares_axial_incapable():
    data = load_bearing("NU205")

    assert data.axial_capable is False
    assert data.interpolation_rule
    assert data.changelog


def test_zero_c0_rejected():
    data = load_bearing("_test_ball")

    with pytest.raises(ValidationError):
        BearingData.model_validate(data.model_dump() | {"C0_static_N": 0.0})


def test_unsorted_e_y_table_rejected():
    data = load_bearing("_test_ball")
    rows = [row.model_dump() for row in data.e_Y_table][::-1]

    with pytest.raises(ValidationError, match="严格递增"):
        BearingData.model_validate(data.model_dump() | {"e_Y_table": rows})


def test_load_bearing_is_cached():
    assert load_bearing("_test_ball") is load_bearing("_test_ball")
