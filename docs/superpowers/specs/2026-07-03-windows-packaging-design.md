# Windows 打包体系设计

日期: 2026-07-03
状态: 设计已确认，待写实施计划

## 目标

为 EPSloadPath（NiceGUI 本地 Web 应用）提供一套 Windows 打包体系，满足：

1. 在 Windows 机器上一条命令 `.\build.ps1` 产出可交付的绿色文件夹 `dist\EPSWorkbench\`。
2. 双击 `EPSWorkbench.exe` 弹出**独立桌面窗口**（无浏览器地址栏），界面与功能与代码层直接运行完全一致。
3. **可复用**：日常代码更新/优化后重跑同一脚本即可，脚本本身基本无需修改。

## 关键决策

| 决策项 | 选择 | 理由 |
|--------|------|------|
| 打包工具 | PyInstaller | 成熟、用户机器无需装 Python |
| 运行形态 | 独立桌面窗口（NiceGUI native / pywebview） | 最像交付级桌面软件，隐藏 127.0.0.1 技术细节 |
| 交付形态 | onedir 文件夹 / 绿色版 | 启动快，更新时可只替换变化文件 |
| 构建环境 | 用户自有 Windows 机器 | PyInstaller 不能跨系统编译 |
| 构建脚本语言 | PowerShell (.ps1) | 能力强、易维护 |
| 源码改动 | 允许（做成不破坏 dev 行为的形式） | 比打包层 monkey-patch 稳健 |

## 架构

### 组成三块

```
EPSloadPath/
  src/epsloadpath/ui/app.py     # 前置修复（改源码）
  pyproject.toml                # 补依赖声明
  packaging/
    win/
      entry.py                  # 冻结应用入口
      eps_workbench.spec        # PyInstaller 配置
      build.ps1                 # 一键构建脚本
      file_version_info.txt     # exe 版本信息模板
      README-packaging.md       # 使用/更新/排错说明
```

### 第 1 块：前置源码修复

打包能在 Windows 跑起来的硬前提。

**修复 1 — 跨平台缓存路径**
`app.py` `main()` 现有 `/tmp/epsloadpath-mpl`、`/tmp/epsloadpath-cache` 硬编码在 Windows 直接崩。
改为基于 `tempfile.gettempdir()` 拼子目录，Win/Mac 通用。

**修复 2 — main() 增加可选 native 模式**
签名改为 `main(*, native: bool = False) -> None`。
- 默认 `native=False`：保持现状 `ui.run(host="127.0.0.1", reload=False, show=False)`，`python -m epsloadpath.ui.app` 行为零变化。
- `native=True`：走 `ui.run(title=..., native=True, reload=False)`（native 模式自动挑空闲端口、自带原生窗口）。
- `__main__` 守卫仍调用 `main()`（不带参数），dev 习惯不变。

**修复 3 — 补依赖声明**
`pyproject.toml` `dependencies` 补 `pandas>=2.0`、`plotly>=5.0`（代码已用但漏声明）。

### 第 2 块：打包骨架

**`entry.py`** — 冻结入口，PyInstaller 打包目标脚本：
```python
import multiprocessing
from epsloadpath.ui.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()   # native 多进程 + 冻结环境必需
    main(native=True)
```

**`eps_workbench.spec`** — PyInstaller 配置要点：
- onedir 模式（`EXE(..., exclude_binaries=True)` + `COLLECT`）。
- datas / hiddenimports 通过 `collect_all` 动态收集，避免手写文件清单：
  - `collect_all('nicegui')`（静态 JS/CSS 资源）
  - `collect_all('pywebview')`（native 窗口后端）
  - `collect_all('plotly')`（validators/package_data JSON）
  - `collect_data_files('epsloadpath')`（**含 bearing JSON 数据库**，因 `loader.py` 用 `Path(__file__).parent` 读取）
  - numpy / pandas 交给 PyInstaller 内置 hook
- `name='EPSWorkbench'`，`console=False`（无黑窗），`version='file_version_info.txt'`，可选 `icon`。
- src 布局：spec 里把 `src` 加入分析路径（`pathex`），保证 `epsloadpath` 可导入。

**`build.ps1`** — 一键构建，参数化：
- 流程：定位仓库根 → 建/复用 `.venv-build` → `pip install .`（含新增的 pandas/plotly）+ `pyinstaller` + `pywebview` → 读取 pyproject `version` → 生成 `file_version_info.txt` → 跑 `pyinstaller eps_workbench.spec` → 产出 `dist\EPSWorkbench\` →（可选）压 zip 为 `EPSWorkbench-<version>.zip`。
- 参数：
  - `-Clean`：删除 build/dist/venv 全量重建
  - `-Zip`：额外产出 zip
  - `-NoVenv`：用当前 Python 环境，不建独立 venv
- 失败即停（`$ErrorActionPreference = 'Stop'`），关键步骤打印中文进度。

**`file_version_info.txt`** — Windows exe 属性版本信息模板，版本号占位由 build.ps1 按 pyproject 注入。

### 第 3 块：可复用性设计

- **代码变更零改脚本**：依赖来源单一（pyproject），spec 用 `collect_all`/`collect_data_files` 而非硬编码文件列表，新增普通 Python 模块自动进包。
- **版本自动化**：产物名与 exe 版本信息均从 pyproject `version` 自动取。
- **依赖新增**：一般只需在 pyproject 加一行；仅当新库带隐藏 C 扩展或非常规资源时，才可能要往 spec 加一行 `collect_all('<lib>')`，README 写明操作。

## 数据流 / 运行时行为

1. 用户双击 `EPSWorkbench.exe`。
2. entry.py 冻结环境启动 → `main(native=True)` → NiceGUI 起本机服务并用 pywebview 拉起原生窗口。
3. 窗口内即完整 Stage1 Workbench，交互与源码运行一致。
4. 轴承等 JSON 数据从打包进 `_internal` 的包目录经 `Path(__file__).parent` 读取。

## 错误处理与边界

- **WebView2 缺失**（旧 Win10 少数机型）：pywebview 无法起窗口。README 说明安装 Microsoft Edge WebView2 Runtime，或回退"自动开浏览器"模式的方法。
- **端口占用**：native 模式自动挑空闲端口，无需固定 8080。
- **杀软误报 / SmartScreen**：未签名 exe 首次运行可能拦截，README 说明处理方式（签名超出本期范围）。
- **构建机缺 C 编译器**：仅纯 wheel 依赖，一般不需要；README 注明。

## 测试 / 验证

- **构建产物验证**：`build.ps1` 跑通产出 `dist\EPSWorkbench\EPSWorkbench.exe`。
- **冒烟测试**：双击 exe，桌面窗口正常弹出，能加载默认工况、切换模块、执行一次重算不报错。
- **数据文件验证**：在打包版触发一次轴承计算（读 JSON），确认不 `FileNotFoundError`。
- **dev 行为回归**：`python -m epsloadpath.ui.app` 仍为 web + show=False；`pytest tests/ -v` 全绿（源码修复不破坏既有测试）。

## 本期非目标

- 代码签名 / 公证
- MSI / 安装向导（仅绿色文件夹 + 可选 zip）
- 自动更新机制
- Mac / Linux 打包
- 跨系统（在 Mac 上产 Windows exe）
