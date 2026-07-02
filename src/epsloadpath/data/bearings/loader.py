"""轴承参数库加载与 e/Y 插值。"""

from pathlib import Path

from epsloadpath.schemas.bearing_data import BearingData

_DATA_DIR = Path(__file__).parent


def load_bearing(designation: str) -> BearingData:
    """按型号读取轴承数据。"""
    path = _DATA_DIR / f"{designation}.json"
    if not path.exists():
        raise FileNotFoundError(f"未找到轴承型号: {designation}")
    return BearingData.model_validate_json(path.read_text(encoding="utf-8"))


def interpolate_e_Y(data: BearingData, fa_over_c0: float) -> tuple[float, float]:
    """按 Fa/C0 线性插值 e、Y；表外钳制到端点。"""
    rows = sorted(data.e_Y_table, key=lambda row: row.fa_over_c0)
    if not rows:
        raise ValueError(f"轴承 {data.designation} 的 e_Y_table 为空")
    if len(rows) == 1:
        return rows[0].e, rows[0].Y
    if fa_over_c0 <= rows[0].fa_over_c0:
        return rows[0].e, rows[0].Y
    if fa_over_c0 >= rows[-1].fa_over_c0:
        return rows[-1].e, rows[-1].Y

    for lo, hi in zip(rows, rows[1:]):
        if lo.fa_over_c0 <= fa_over_c0 <= hi.fa_over_c0:
            fraction = (fa_over_c0 - lo.fa_over_c0) / (hi.fa_over_c0 - lo.fa_over_c0)
            e = lo.e + fraction * (hi.e - lo.e)
            Y = lo.Y + fraction * (hi.Y - lo.Y)
            return e, Y

    return rows[-1].e, rows[-1].Y
