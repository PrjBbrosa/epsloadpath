"""结果追溯结构。"""

from pydantic import BaseModel


class TraceStep(BaseModel):
    """单步追溯信息。"""

    name: str
    expression: str
    value: float
