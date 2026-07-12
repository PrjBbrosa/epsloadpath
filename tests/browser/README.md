# 浏览器回归套件（Playwright）

把一次性手工浏览器冒烟固化为仓库内可重复的端到端回归，覆盖工作台 UI 的 8 条主路径。

## 运行

```bash
PYTHONPATH=src .venv/bin/python -m pytest tests/browser --run-browser -q
```

等价地，也可用环境变量开关（便于从上级目录一起跑）：

```bash
EPS_BROWSER_TESTS=1 PYTHONPATH=src .venv/bin/python -m pytest tests/browser -q
```

## 前置条件

- 已安装 `playwright` 且本机装有 Google Chrome（套件用 `channel="chrome"` 启动，不额外下载 Chromium）。
- **8080 端口空闲**：应用入口未暴露端口参数，NiceGUI 固定监听 8080。套件会以子进程方式
  自启 `PYTHONPATH=src python -m epsloadpath.ui.app`，用完自动终止。若 8080 已被占用
  （例如本机正开着一份工作台），套件会整体跳过，避免误连到外部实例——此时请先关闭该实例。

## 默认套件不受影响

这些用例统一带 `browser` 标记，未加 `--run-browser`/`EPS_BROWSER_TESTS=1` 时在收集阶段被跳过。
因此默认执行 `PYTHONPATH=src .venv/bin/python -m pytest tests/ -q` 的 passed 计数保持不变，
浏览器用例显示为 skipped。

Playwright 未安装、Chrome 无法启动、或 8080 被占用时，套件同样优雅跳过而非报错。

## 覆盖点

| 文件 | 覆盖路径 |
|------|---------|
| `test_browser_home.py` | 首页加载：9+ 拓扑节点、Summary 概览、0 console error |
| `test_browser_detail.py` | 单击蜗杆轴出 R_L/R_R 与三标签页；双击进轴详图面包屑、Esc 返回且选中保留 |
| `test_browser_viewport.py` | 视口：`+` 100%→125%，`F` 回 fit |
| `test_browser_overload.py` | 超限工况：worm_mesh 扭矩改 200 重算 → 诊断计数 (4) |
| `test_browser_case_compare.py` | 工况流：存"基准"→改扭矩重算→存"高载"→进入对比（顶栏"对比中"、画布 Δ%）→退出对比 |
| `test_browser_sweep.py` | 扫描两次 → 图例出现两条 run（`· 1`、`· 2`） |
| `test_browser_restore.py` | P2-1 回归：编辑 torque=777 后不失焦直接点"恢复示例参数"→ chip 为"示例参数"、torque 回默认 10 |

> 文件名统一带 `test_browser_` 前缀，避免与 `tests/` 其它目录同名模块在收集期冲突。

每个用例使用全新浏览器上下文（一页一态），工况/对比/扫描等服务端会话级状态天然隔离。
