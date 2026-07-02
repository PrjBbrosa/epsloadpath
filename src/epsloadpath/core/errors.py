"""项目级异常定义。

异常使用约定:
  - 非法输入参数（几何冲突、越界值）: ValueError / pydantic ValidationError
  - 模型能力边界（参数合法但当前求解器不支持）: UnsupportedConfigurationError
  - 端口连接契约违反: PortMismatchError
"""


class EPSLoadPathError(Exception):
    """项目级基础异常。"""


class PortMismatchError(EPSLoadPathError):
    """端口连接契约不匹配异常。"""


class UnsupportedConfigurationError(EPSLoadPathError):
    """当前求解器不支持的配置异常。"""
