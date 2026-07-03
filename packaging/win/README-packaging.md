# Windows 打包说明

在 **Windows** 机器上把 EPSloadPath 打包成双击即用的绿色桌面软件。

## 前置

- Windows 10/11
- Python 3.12+（安装时勾选 Add to PATH）
- 首次运行若杀软/SmartScreen 拦截未签名 exe，选"仍要运行"。

## 一键构建

在仓库根打开 PowerShell：

```powershell
cd packaging\win
.\build.ps1            # 默认：复用 .venv-build，产出 dist\EPSWorkbench\
.\build.ps1 -Clean     # 全清重建（依赖变动/构建异常时用）
.\build.ps1 -Zip       # 额外产出 dist\EPSWorkbench-<version>.zip
.\build.ps1 -NoVenv    # 用当前 Python 环境，不建独立 venv
```

> 若提示脚本被策略阻止，先执行一次：
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`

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

- **双击无窗口 / 报 WebView 相关错误**：安装 "Microsoft Edge WebView2 Runtime"
  （Win11 及大多数 Win10 已预装）。仍不行时可临时改用浏览器模式：
  编辑 `entry.py` 把 `main(native=True)` 改为 `main()`，重打包后启动会起本地服务，
  手动用浏览器打开控制台提示的 `127.0.0.1` 地址。
- **打包版一算轴承报 FileNotFoundError**：说明 JSON 数据库未打进；确认 spec 的
  `collect_data_files("epsloadpath")` 存在并 `-Clean` 重建。
- **启动慢**：onedir 首次启动需释放依赖，属正常；后续更快。
