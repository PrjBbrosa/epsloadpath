"""项目级异常定义。"""


class EPSLoadPathError(Exception):
    """项目级基础异常。"""


class PortMismatchError(EPSLoadPathError):
    """端口连接契约不匹配异常。"""


class UnsupportedConfigurationError(EPSLoadPathError):
    """当前求解器不支持的配置异常。"""
