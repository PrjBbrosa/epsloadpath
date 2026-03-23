"""Block 协议和基类定义。"""

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field

from epsloadpath.core.ports import Port, PortDirection
from epsloadpath.core.tracing import TraceStep


class BlockMeta(BaseModel):
    """模块元信息。"""
    name: str
    version: str
    description: str


class BlockResult(BaseModel):
    """Block 计算结果。"""
    outputs: dict[str, Any]
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)


class BlockBase(ABC):
    """计算模块基类。"""

    @property
    @abstractmethod
    def meta(self) -> BlockMeta:
        ...

    @property
    @abstractmethod
    def ports(self) -> list[Port]:
        ...

    @abstractmethod
    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        ...

    def get_port(self, name: str) -> Port | None:
        for port in self.ports:
            if port.name == name:
                return port
        return None

    @property
    def input_port_names(self) -> list[str]:
        return [p.name for p in self.ports if p.direction == PortDirection.IN]

    @property
    def output_port_names(self) -> list[str]:
        return [p.name for p in self.ports if p.direction == PortDirection.OUT]
