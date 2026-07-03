# 任务报告：Windows 打包体系

## Summary

为 EPSloadPath 落地一套可复用的 Windows PyInstaller 打包体系，`packaging\win\build.ps1` 一键产出双击即弹独立桌面窗口的绿色文件夹。

## Scope

变更/新增文件：

- `src/epsloadpath/ui/app.py`（改）：跨平台缓存目录，新增 `_prepare_cache_env`/`_run_kwargs`，`main` 增加 `native` 关键字开关
- `pyproject.toml`（改）：补 `pandas`、`plotly` 依赖声明
- `tests/ui/test_packaging_runtime.py`（新）：4 项辅助函数测试
- `packaging/win/entry.py`（新）：冻结入口，`freeze_support` + `main(native=True)`
- `packaging/win/eps_workbench.spec`（新）：PyInstaller onedir 配置
- `packaging/win/build.ps1`（新）：一键构建脚本（`-Clean`/`-Zip`/`-NoVenv`）
- `packaging/win/file_version_info.txt`（新）：exe 版本信息模板
- `packaging/win/README-packaging.md`（新）：构建/更新/排错说明
- `.gitignore`（改）：忽略 build/dist/.venv-build/生成的版本文件
- `docs/superpowers/specs/2026-07-03-windows-packaging-design.md`、`docs/superpowers/plans/2026-07-03-windows-packaging.md`（新）：设计与计划

## Architecture Decisions

- **PyInstaller onedir + native 桌面窗口**：交付级体验，隐藏 127.0.0.1 技术细节；文件夹形态启动快、可增量替换。
- **源码改动不破坏 dev 行为**：`main(*, native=False)` 默认仍为 `ui.run(host="127.0.0.1", reload=False, show=False)`，`python -m epsloadpath.ui.app` 零变化；仅打包入口传 `native=True`。
- **收集策略动态化**：spec 用 `collect_all`/`collect_data_files`，日常新增普通模块无需改 spec，满足"以后代码更新也能用"。
- **版本单一来源**：build.ps1 从 `pyproject.toml` 读 `version` 注入产物名与 exe 属性。
- **数据文件必打**：`bearing/loader.py` 用 `Path(__file__).parent` 读 JSON，spec 以 `collect_data_files("epsloadpath")` 保证参数库进包。

## Verification

Mac 侧可验证项全部通过：

- `pytest tests/ui/test_packaging_runtime.py` → 4 passed
- `pytest tests/ui/` 全量 → 62 passed（无回归）
- entry.py / spec 语法编译通过，entry 有 `__main__` 守卫
- build.ps1 版本注入逻辑经 Python 模拟：`0.1.0` → `filevers=(0, 1, 0, 0)`，无残留占位符

## Remaining Work

- **Task 4（用户在 Windows 执行）**：`cd packaging\win; .\build.ps1 -Clean` 实机构建，双击 exe 冒烟：桌面窗口弹出、默认工况加载、重算、点开轴承模块无 `FileNotFoundError`。
- 未纳入本期（非目标）：代码签名/公证、MSI 安装向导、自动更新、Mac/Linux 打包、跨系统构建。
