"""轴承参数库加载与 e/Y 插值。"""

from functools import lru_cache
from pathlib import Path

from epsloadpath.schemas.bearing_data import BearingData

_DATA_DIR = Path(__file__).parent


def bearing_designation_exists(designation: str) -> bool:
    """返回型号是否存在于受版本管理的本地轴承参数库。"""
    return bool(designation) and (_DATA_DIR / f"{designation}.json").is_file()


@lru_cache(maxsize=None)
def load_bearing(designation: str) -> BearingData:
    """按型号读取轴承数据。"""
    path = _DATA_DIR / f"{designation}.json"
    if not bearing_designation_exists(designation):
        raise FileNotFoundError(f"未找到轴承型号: {designation}")
    return BearingData.model_validate_json(path.read_text(encoding="utf-8"))


def interpolate_e_Y(data: BearingData, fa_over_c0: float) -> tuple[float, float]:
    """按 Fa/C0 线性插值 e、Y；表外钳制到端点。"""
    rows = data.e_Y_table
    if not rows:
        raise ValueError(f"轴承 {data.designation} 的 e_Y_table 为空")
    if fa_over_c0 <= rows[0].fa_over_c0 or len(rows) == 1:
        return rows[0].e, rows[0].Y
    if fa_over_c0 >= rows[-1].fa_over_c0:
        return rows[-1].e, rows[-1].Y

    for low, high in zip(rows, rows[1:]):
        if fa_over_c0 <= high.fa_over_c0:
            fraction = (fa_over_c0 - low.fa_over_c0) / (
                high.fa_over_c0 - low.fa_over_c0
            )
            e = low.e + fraction * (high.e - low.e)
            Y = low.Y + fraction * (high.Y - low.Y)
            return e, Y

    raise AssertionError("不可达: fa_over_c0 已被端点钳制覆盖")
