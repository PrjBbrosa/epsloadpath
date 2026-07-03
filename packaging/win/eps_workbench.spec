# -*- mode: python ; coding: utf-8 -*-
"""EPSloadPath Windows onedir 打包配置。

收集策略用 collect_all/collect_data_files 动态获取，日常新增模块无需改本文件。
关键点：
- nicegui：静态 JS/CSS 资源
- pywebview：native 桌面窗口后端
- plotly：validators/package_data JSON
- epsloadpath：含 bearing JSON 数据库（loader.py 用 Path(__file__).parent 读取）
"""

import os
from PyInstaller.utils.hooks import collect_all, collect_data_files

# 本 spec 位于 packaging/win/，仓库根为其上两级；src 布局需加入分析路径
_SPEC_DIR = os.path.dirname(os.path.abspath(SPEC))  # noqa: F821  SPEC 由 PyInstaller 注入
_REPO_ROOT = os.path.abspath(os.path.join(_SPEC_DIR, "..", ".."))
_SRC_DIR = os.path.join(_REPO_ROOT, "src")
_ENTRY = os.path.join(_SPEC_DIR, "entry.py")
_VERSION_FILE = os.path.join(_SPEC_DIR, "file_version_info.generated.txt")

datas = []
binaries = []
hiddenimports = []

for _pkg in ("nicegui", "pywebview", "plotly"):
    _d, _b, _h = collect_all(_pkg)
    datas += _d
    binaries += _b
    hiddenimports += _h

# epsloadpath 只需带上数据文件（JSON 参数库等），代码经 pathex 正常导入
datas += collect_data_files("epsloadpath")

a = Analysis(
    [_ENTRY],
    pathex=[_SRC_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EPSWorkbench",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    version=_VERSION_FILE if os.path.exists(_VERSION_FILE) else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="EPSWorkbench",
)
