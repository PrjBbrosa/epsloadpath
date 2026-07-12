"""轴承数据库加载器测试。"""

import pytest
from pydantic import ValidationError

from epsloadpath.data.bearings.loader import (
    bearing_designation_exists,
    interpolate_e_Y,
    load_bearing,
)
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


def test_designation_match_is_case_sensitive_and_portable():
    """P3-9：型号匹配须区分大小写，避免 macOS 大小写不敏感 FS 放行小写型号。

    库里存在 NU205.json；在大小写不敏感文件系统上 open('nu205.json') 会命中，
    使 schema 误判放行，同一 .epsmodel 在 Linux 上却校验失败。改为对实际文件名
    做精确成员判断后，小写型号在任何平台都一致地被拒绝。
    """
    assert bearing_designation_exists("NU205") is True
    assert bearing_designation_exists("6205") is True
    assert bearing_designation_exists("nu205") is False
    assert bearing_designation_exists("Nu205") is False
    assert bearing_designation_exists("") is False


def test_lowercase_designation_rejected_by_load_bearing():
    with pytest.raises(FileNotFoundError, match="轴承型号"):
        load_bearing("nu205")


def test_bearing_spec_schema_rejects_lowercase_designation():
    """schema 校验链须同样拒绝小写型号，保证 .epsmodel 跨平台可移植。"""
    from epsloadpath.schemas.inputs import BearingSpec

    ok = BearingSpec(name="L", position_x_mm=0.0, designation="NU205")
    assert ok.designation == "NU205"

    with pytest.raises(ValidationError, match="参数库"):
        BearingSpec(name="L", position_x_mm=0.0, designation="nu205")
