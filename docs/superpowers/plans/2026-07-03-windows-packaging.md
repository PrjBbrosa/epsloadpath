# Windows 打包体系 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 EPSloadPath 提供一套可复用的 Windows PyInstaller 打包体系，一条命令产出双击即弹独立桌面窗口的绿色文件夹。

**Architecture:** 先做三处不破坏 dev 行为的源码修复（跨平台缓存路径、`main(native=)` 开关、补依赖声明），再在 `packaging/win/` 落地冻结入口 `entry.py`、PyInstaller `eps_workbench.spec`、一键 `build.ps1`、exe 版本信息模板与说明文档。

**Tech Stack:** Python 3.12+、NiceGUI（native/pywebview 桌面模式）、PyInstaller（onedir）、PowerShell。

## Global Constraints

- 源码修复不得改变 dev 行为：`python -m epsloadpath.ui.app` 仍为 `ui.run(host="127.0.0.1", reload=False, show=False)`，`__main__` 守卫仍调用不带参数的 `main()`。
- 所有注释和 docstring 使用中文，参数名/变量名英文。
- 缓存目录基于 `tempfile.gettempdir()`，Win/Mac 通用，禁止硬编码 `/tmp`。
- PyInstaller 交付形态：onedir 文件夹（绿色版），`console=False`。
- 打包收集用 `collect_all`/`collect_data_files` 动态策略，禁止硬编码文件清单。
- 版本号唯一来源：`pyproject.toml` 的 `version`（当前 `0.1.0`）。
- commit message 英文，格式 `<type>: <description>`。
- 最终 PyInstaller 构建与桌面窗口冒烟须在用户 Windows 机器执行；本机（Mac）只验证 Python 侧改动与静态语法。

---

### Task 1: 源码前置修复（跨平台缓存 + native 开关 + 依赖声明）

**Files:**
- Modify: `src/epsloadpath/ui/app.py`（顶部 import 增加 `tempfile`；重构 `main`，新增 `_prepare_cache_env` 与 `_run_kwargs` 两个纯函数）
- Modify: `pyproject.toml:10-14`（`dependencies` 补 `pandas`、`plotly`）
- Test: `tests/ui/test_packaging_runtime.py`（新建）

**Interfaces:**
- Produces:
  - `_prepare_cache_env() -> tuple[str, str]`：返回 `(mpl_dir, cache_dir)`，均位于 `tempfile.gettempdir()` 下，已创建并写入 `os.environ` 的 `MPLCONFIGDIR`/`XDG_CACHE_HOME`。
  - `_run_kwargs(native: bool) -> dict[str, Any]`：`native=False` 返回 `{"title": "EPS Stage1 Workbench", "reload": False, "host": "127.0.0.1", "show": False}`；`native=True` 返回 `{"title": "EPS Stage1 Workbench", "reload": False, "native": True}`（不含 `host`/`show`）。
  - `main(*, native: bool = False) -> None`：Task 2 的 `entry.py` 以 `main(native=True)` 调用。

- [ ] **Step 1: 写失败测试**

新建 `tests/ui/test_packaging_runtime.py`：

```python
"""打包运行时辅助函数测试：跨平台缓存目录与 ui.run 参数开关。"""

import inspect
import tempfile

from epsloadpath.ui.app import _prepare_cache_env, _run_kwargs, main


def test_prepare_cache_env_uses_tempdir_and_creates_dirs():
    import os

    mpl_dir, cache_dir = _prepare_cache_env()

    tmp_root = tempfile.gettempdir()
    assert mpl_dir.startswith(tmp_root)
    assert cache_dir.startswith(tmp_root)
    assert os.path.isdir(mpl_dir)
    assert os.path.isdir(cache_dir)
    assert os.environ["MPLCONFIGDIR"] == mpl_dir
    assert os.environ["XDG_CACHE_HOME"] == cache_dir


def test_run_kwargs_web_mode_matches_legacy_behavior():
    kwargs = _run_kwargs(native=False)

    assert kwargs == {
        "title": "EPS Stage1 Workbench",
        "reload": False,
        "host": "127.0.0.1",
        "show": False,
    }


def test_run_kwargs_native_mode_opens_desktop_window():
    kwargs = _run_kwargs(native=True)

    assert kwargs["native"] is True
    assert kwargs["reload"] is False
    assert kwargs["title"] == "EPS Stage1 Workbench"
    assert "host" not in kwargs
    assert "show" not in kwargs


def test_main_accepts_native_keyword_only_arg():
    sig = inspect.signature(main)
    assert "native" in sig.parameters
    param = sig.parameters["native"]
    assert param.kind is inspect.Parameter.KEYWORD_ONLY
    assert param.default is False
```

- [ ] **Step 2: 跑测试确认失败**

Run: `pytest tests/ui/test_packaging_runtime.py -v`
Expected: FAIL，`ImportError: cannot import name '_prepare_cache_env'`（函数尚未定义）。

- [ ] **Step 3: 顶部 import 增加 tempfile**

`src/epsloadpath/ui/app.py` 顶部 `import os` 行上方或下方加入：

```python
import tempfile
```

（放在 `import os` 之后，保持字母序附近即可。）

- [ ] **Step 4: 新增两个纯函数并重构 main**

将 `src/epsloadpath/ui/app.py` 中现有的：

```python
def main() -> None:
    """启动 NiceGUI 工作台。"""
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/epsloadpath-mpl")
    os.environ.setdefault("XDG_CACHE_HOME", "/tmp/epsloadpath-cache")
    os.makedirs(os.environ["MPLCONFIGDIR"], exist_ok=True)
    os.makedirs(os.environ["XDG_CACHE_HOME"], exist_ok=True)
```

替换为：

```python
_APP_TITLE = "EPS Stage1 Workbench"


def _prepare_cache_env() -> tuple[str, str]:
    """在系统临时目录下准备 matplotlib/缓存目录并写入环境变量（Win/Mac 通用）。"""
    tmp_root = tempfile.gettempdir()
    mpl_dir = os.path.join(tmp_root, "epsloadpath-mpl")
    cache_dir = os.path.join(tmp_root, "epsloadpath-cache")
    os.environ.setdefault("MPLCONFIGDIR", mpl_dir)
    os.environ.setdefault("XDG_CACHE_HOME", cache_dir)
    os.makedirs(os.environ["MPLCONFIGDIR"], exist_ok=True)
    os.makedirs(os.environ["XDG_CACHE_HOME"], exist_ok=True)
    return os.environ["MPLCONFIGDIR"], os.environ["XDG_CACHE_HOME"]


def _run_kwargs(native: bool) -> dict[str, Any]:
    """构造 ui.run 参数：native 桌面窗口 或 本地 Web（show=False，等同旧行为）。"""
    kwargs: dict[str, Any] = {"title": _APP_TITLE, "reload": False}
    if native:
        # native 模式经 pywebview 弹原生窗口，自动挑空闲端口，无需 host/show
        kwargs["native"] = True
    else:
        kwargs["host"] = "127.0.0.1"
        kwargs["show"] = False
    return kwargs


def main(*, native: bool = False) -> None:
    """启动 NiceGUI 工作台。native=True 时以独立桌面窗口运行（打包场景）。"""
    _prepare_cache_env()
```

（`main` 函数体后续 `from nicegui import ui ...`、`safe_setup`、`state_holder`、`@ui.page`、`render` 等原有内容保持不变。）

- [ ] **Step 5: 把 main 结尾的 ui.run 改为使用 _run_kwargs**

将 `src/epsloadpath/ui/app.py` `main` 结尾：

```python
    ui.run(
        title="EPS Stage1 Workbench",
        host="127.0.0.1",
        reload=False,
        show=False,
    )
```

替换为：

```python
    ui.run(**_run_kwargs(native))
```

- [ ] **Step 6: 跑测试确认通过**

Run: `pytest tests/ui/test_packaging_runtime.py -v`
Expected: 4 项全部 PASS。

- [ ] **Step 7: pyproject 补依赖**

`pyproject.toml` 的 `dependencies` 由：

```toml
dependencies = [
  "nicegui>=2.0",
  "numpy>=2.0",
  "pydantic>=2.0",
]
```

改为：

```toml
dependencies = [
  "nicegui>=2.0",
  "numpy>=2.0",
  "pydantic>=2.0",
  "pandas>=2.0",
  "plotly>=5.0",
]
```

- [ ] **Step 8: 跑全量 UI 测试确认无回归**

Run: `pytest tests/ui/ -v`
Expected: 全部 PASS（含既有 `test_app_smoke.py`、`test_app_logic.py` 等）。

- [ ] **Step 9: 提交**

```bash
git add src/epsloadpath/ui/app.py pyproject.toml tests/ui/test_packaging_runtime.py
git commit -m "fix: cross-platform cache dirs and native run mode for packaging"
```

---

### Task 2: 冻结入口 entry.py 与 PyInstaller spec

**Files:**
- Create: `packaging/win/entry.py`
- Create: `packaging/win/eps_workbench.spec`
- Test: 本机静态验证（语法编译 + 入口导入安全性），无新增 pytest 文件

**Interfaces:**
- Consumes: Task 1 的 `main(*, native: bool = False)`。
- Produces:
  - `packaging/win/entry.py`：PyInstaller 打包目标脚本，`__main__` 下 `multiprocessing.freeze_support()` + `main(native=True)`。
  - `packaging/win/eps_workbench.spec`：Task 3 的 `build.ps1` 以 `pyinstaller packaging/win/eps_workbench.spec` 调用，产出 `dist/EPSWorkbench/`。

- [ ] **Step 1: 写 entry.py**

创建 `packaging/win/entry.py`：

```python
"""EPSloadPath 打包冻结入口。

以独立桌面窗口（NiceGUI native / pywebview）启动工作台。
freeze_support 供 PyInstaller 冻结环境下的多进程正确初始化。
"""

import multiprocessing

from epsloadpath.ui.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main(native=True)
```

- [ ] **Step 2: 写 eps_workbench.spec**

创建 `packaging/win/eps_workbench.spec`：

```python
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
_VERSION_FILE = os.path.join(_SPEC_DIR, "file_version_info.txt")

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
```

- [ ] **Step 3: 静态语法验证**

Run:
```bash
python -c "compile(open('packaging/win/entry.py').read(), 'entry.py', 'exec'); print('entry ok')"
python -c "compile(open('packaging/win/eps_workbench.spec').read(), 'spec', 'exec'); print('spec ok')"
```
Expected: 打印 `entry ok` 与 `spec ok`，无语法异常。（spec 用到的 `Analysis/PYZ/EXE/COLLECT/SPEC` 由 PyInstaller 运行时注入，此处仅验证 Python 语法。）

- [ ] **Step 4: 入口导入安全性验证**

确认导入 `entry.py` 不会触发 `main`（无 `__main__` 时应无副作用）。

Run:
```bash
python -c "import ast,sys; t=ast.parse(open('packaging/win/entry.py').read()); assert any(isinstance(n,ast.If) for n in t.body), 'entry 必须用 __main__ 守卫'; print('guard ok')"
```
Expected: 打印 `guard ok`。

- [ ] **Step 5: 提交**

```bash
git add packaging/win/entry.py packaging/win/eps_workbench.spec
git commit -m "feat: add pyinstaller entry and spec for windows packaging"
```

---

### Task 3: build.ps1 一键构建脚本、版本信息模板与说明文档

**Files:**
- Create: `packaging/win/build.ps1`
- Create: `packaging/win/file_version_info.txt`
- Create: `packaging/win/README-packaging.md`
- Test: 本机静态审阅（无 pwsh，无法执行；最终在 Windows 运行）

**Interfaces:**
- Consumes: Task 2 的 `eps_workbench.spec`、`entry.py`；Task 1 的 pyproject `version`。
- Produces: `dist/EPSWorkbench/EPSWorkbench.exe`（绿色文件夹），可选 `dist/EPSWorkbench-<version>.zip`。

- [ ] **Step 1: 写 file_version_info.txt**

创建 `packaging/win/file_version_info.txt`（`__VERSION_TUPLE__`/`__VERSION_STR__` 占位符由 build.ps1 按 pyproject 版本注入到临时副本）：

```
# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=(__VERSION_TUPLE__),
    prodvers=(__VERSION_TUPLE__),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0),
  ),
  kids=[
    StringFileInfo(
      [
        StringTable(
          '080404b0',
          [
            StringStruct('CompanyName', 'EPSloadPath'),
            StringStruct('FileDescription', 'EPS 传动链载荷分析平台'),
            StringStruct('FileVersion', '__VERSION_STR__'),
            StringStruct('InternalName', 'EPSWorkbench'),
            StringStruct('OriginalFilename', 'EPSWorkbench.exe'),
            StringStruct('ProductName', 'EPS Stage1 Workbench'),
            StringStruct('ProductVersion', '__VERSION_STR__'),
          ],
        )
      ]
    ),
    VarFileInfo([VarStruct('Translation', [2052, 1200])]),
  ],
)
```

- [ ] **Step 2: 写 build.ps1**

创建 `packaging/win/build.ps1`：

```powershell
<#
.SYNOPSIS
    EPSloadPath Windows 一键打包脚本（PyInstaller onedir，独立桌面窗口）。
.DESCRIPTION
    在仓库内建/复用 .venv-build 虚拟环境，安装依赖与 pyinstaller，
    从 pyproject.toml 读取版本注入 exe 版本信息，产出 dist\EPSWorkbench\。
    日常代码更新后重跑本脚本即可，脚本本身通常无需修改。
.PARAMETER Clean
    删除 build/dist/.venv-build 全量重建。
.PARAMETER Zip
    额外把产物压缩为 dist\EPSWorkbench-<version>.zip。
.PARAMETER NoVenv
    使用当前 Python 环境，不建独立 venv。
.EXAMPLE
    .\build.ps1
    .\build.ps1 -Clean -Zip
#>
[CmdletBinding()]
param(
    [switch]$Clean,
    [switch]$Zip,
    [switch]$NoVenv
)

$ErrorActionPreference = 'Stop'

# --- 路径定位 ---
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir '..\..')
$SpecFile = Join-Path $ScriptDir 'eps_workbench.spec'
$VersionTemplate = Join-Path $ScriptDir 'file_version_info.txt'
$PyProject = Join-Path $RepoRoot 'pyproject.toml'
$VenvDir = Join-Path $RepoRoot '.venv-build'
$BuildDir = Join-Path $RepoRoot 'build'
$DistDir = Join-Path $RepoRoot 'dist'

Write-Host '==> EPSloadPath Windows 打包开始' -ForegroundColor Cyan
Set-Location $RepoRoot

# --- 读取版本号 ---
$versionLine = Select-String -Path $PyProject -Pattern '^\s*version\s*=\s*"([^"]+)"' | Select-Object -First 1
if (-not $versionLine) { throw '未能从 pyproject.toml 读取 version' }
$Version = $versionLine.Matches[0].Groups[1].Value
Write-Host "==> 版本: $Version" -ForegroundColor Cyan

# --- Clean ---
if ($Clean) {
    Write-Host '==> 清理 build/dist/.venv-build' -ForegroundColor Yellow
    foreach ($d in @($BuildDir, $DistDir, $VenvDir)) {
        if (Test-Path $d) { Remove-Item -Recurse -Force $d }
    }
}

# --- Python 环境 ---
if ($NoVenv) {
    $Py = 'python'
} else {
    if (-not (Test-Path $VenvDir)) {
        Write-Host '==> 创建构建虚拟环境 .venv-build' -ForegroundColor Cyan
        python -m venv $VenvDir
    }
    $Py = Join-Path $VenvDir 'Scripts\python.exe'
}

# --- 安装依赖 ---
Write-Host '==> 安装项目依赖与 pyinstaller' -ForegroundColor Cyan
& $Py -m pip install --upgrade pip
& $Py -m pip install $RepoRoot
& $Py -m pip install pyinstaller pywebview

# --- 注入版本信息 ---
$VersionTuple = ($Version.Split('.') + @('0', '0', '0', '0'))[0..3] -join ', '
$VersionInfoOut = Join-Path $ScriptDir 'file_version_info.generated.txt'
(Get-Content $VersionTemplate -Raw) `
    -replace '__VERSION_TUPLE__', $VersionTuple `
    -replace '__VERSION_STR__', $Version |
    Set-Content -Path $VersionInfoOut -Encoding UTF8

# --- PyInstaller ---
Write-Host '==> 运行 PyInstaller' -ForegroundColor Cyan
& $Py -m PyInstaller --noconfirm --clean `
    --distpath $DistDir --workpath $BuildDir `
    $SpecFile

$ExePath = Join-Path $DistDir 'EPSWorkbench\EPSWorkbench.exe'
if (-not (Test-Path $ExePath)) { throw "打包失败：未找到 $ExePath" }
Write-Host "==> 产物: $ExePath" -ForegroundColor Green

# --- 可选 zip ---
if ($Zip) {
    $ZipPath = Join-Path $DistDir "EPSWorkbench-$Version.zip"
    if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }
    Write-Host "==> 压缩 $ZipPath" -ForegroundColor Cyan
    Compress-Archive -Path (Join-Path $DistDir 'EPSWorkbench\*') -DestinationPath $ZipPath
    Write-Host "==> zip 完成: $ZipPath" -ForegroundColor Green
}

Write-Host '==> 打包完成' -ForegroundColor Green
```

- [ ] **Step 3: 生成文件加入 .gitignore**

确认 `.gitignore` 含以下条目（无则追加）：

```
/build/
/dist/
/.venv-build/
packaging/win/file_version_info.generated.txt
```

Run: `python -c "import pathlib,io; p=pathlib.Path('.gitignore'); print(p.read_text() if p.exists() else '<无 .gitignore>')"`
若缺失条目则用编辑器追加上述行。

- [ ] **Step 4: 写 README-packaging.md**

创建 `packaging/win/README-packaging.md`：

```markdown
# Windows 打包说明

在 **Windows** 机器上把 EPSloadPath 打包成双击即用的绿色桌面软件。

## 前置

- Windows 10/11
- Python 3.12+（勾选 Add to PATH）
- 首次运行若杀软/SmartScreen 拦截未签名 exe，选“仍要运行”。

## 一键构建

在仓库根打开 PowerShell：

```powershell
cd packaging\win
.\build.ps1            # 默认：复用 .venv-build，产出 dist\EPSWorkbench\
.\build.ps1 -Clean     # 全清重建（依赖变动/构建异常时用）
.\build.ps1 -Zip       # 额外产出 dist\EPSWorkbench-<version>.zip
.\build.ps1 -NoVenv    # 用当前 Python 环境，不建独立 venv
```

产物：`dist\EPSWorkbench\EPSWorkbench.exe`，双击弹独立桌面窗口。整个 `EPSWorkbench` 文件夹拷给同事即可用。

## 日常更新

改完代码后重跑 `.\build.ps1` 即可，脚本本身通常无需修改。
版本号改 `pyproject.toml` 的 `version`，产物名与 exe 属性自动跟随。

## 新增依赖

- 一般：在 `pyproject.toml` 的 `dependencies` 加一行，脚本自动装并打包。
- 少数带隐藏 C 扩展或非常规资源的库：若打包版报 `ModuleNotFoundError` 或缺资源，
  在 `eps_workbench.spec` 顶部循环里加库名，例如：

  ```python
  for _pkg in ("nicegui", "pywebview", "plotly", "你的新库"):
  ```

## 常见问题

- **双击无窗口 / 报 WebView 相关错误**：安装 “Microsoft Edge WebView2 Runtime”
  （Win11 及大多数 Win10 已预装）。仍不行时可临时改用浏览器模式：
  编辑 `entry.py` 把 `main(native=True)` 改为 `main()`，重打包后启动会起本地服务，
  手动用浏览器打开控制台提示的 `127.0.0.1` 地址。
- **打包版一算轴承报 FileNotFoundError**：说明 JSON 数据库未打进；确认 spec 的
  `collect_data_files("epsloadpath")` 存在并 `-Clean` 重建。
- **启动慢**：onedir 首次启动需释放依赖，属正常；后续更快。
```

- [ ] **Step 5: 提交**

```bash
git add packaging/win/build.ps1 packaging/win/file_version_info.txt packaging/win/README-packaging.md .gitignore
git commit -m "feat: add windows build.ps1 with version info and packaging readme"
```

---

### Task 4: Windows 机器实机构建与冒烟验证（用户执行）

**Files:** 无代码改动；如构建暴露问题，回到对应 Task 修复。

**Interfaces:** Consumes: Task 1–3 全部产物。

- [ ] **Step 1: 在 Windows 仓库根执行构建**

```powershell
cd packaging\win
.\build.ps1 -Clean
```
Expected: 结尾打印 `==> 打包完成`，生成 `dist\EPSWorkbench\EPSWorkbench.exe`。

- [ ] **Step 2: 桌面窗口冒烟**

双击 `dist\EPSWorkbench\EPSWorkbench.exe`。
Expected: 弹出独立桌面窗口（无浏览器地址栏），标题 `EPS Stage1 Workbench`，默认工况已加载。

- [ ] **Step 3: 交互与数据文件验证**

在窗口内：切换/点击模块、修改一个参数后触发重算、点开涉及轴承的模块。
Expected: 重算成功、模块详情正常显示，无 `FileNotFoundError`（证明 JSON 数据库已打包）。

- [ ] **Step 4: dev 行为回归确认（可选，在开发环境）**

```bash
python -m epsloadpath.ui.app
```
Expected: 仍为本地 Web + `show=False`（不自动开浏览器），与打包前行为一致。

---

## Self-Review

- **Spec 覆盖**：跨平台缓存 → Task1 Step3-4；native 开关 → Task1 Step4-5 + Task2；补依赖 → Task1 Step7；entry.py → Task2；spec/collect_all/JSON 数据 → Task2 Step2；build.ps1/参数化/版本自动化 → Task3 Step2；file_version_info → Task3 Step1；README/WebView2/排错 → Task3 Step4；实机构建与冒烟 → Task4。全部有对应任务。
- **占位符**：`file_version_info.txt` 的 `__VERSION_TUPLE__`/`__VERSION_STR__` 是**有意占位**，由 build.ps1 Step2 明确注入，非计划缺口。其余无 TBD/TODO。
- **类型一致**：`main(*, native=False)`（Task1 定义）在 Task2 `entry.py` 以 `main(native=True)` 调用一致；`_run_kwargs(native)`/`_prepare_cache_env()` 命名前后一致；spec 产物名 `EPSWorkbench` 与 build.ps1 中 `dist\EPSWorkbench\EPSWorkbench.exe` 路径一致。
