# Stage1 UI Workbench

## 用途

`Stage1 UI Workbench` 是当前 `EPSloadPath` 的本地前端初版。

它提供：

- 默认示例参数加载
- 页面启动即展示已计算结果
- 参数修改后手动重新计算
- 总览结果卡片
- 模块级结果摘要
- `checks`、`assumptions` 与 `trace` 查看

当前限制：

- 仅支持 `Stage1`
- 仅支持本地单用户使用
- 仅支持手动重算，不做自动联动

## 依赖安装

如果你还没有把项目装进当前 Python 环境，先执行：

```bash
python3 -m pip install -e .
```

如果你只想临时运行源码，也可以直接用 `PYTHONPATH=src` 启动。

## 本地启动

推荐命令：

```bash
PYTHONPATH=src python3 -m epsloadpath.ui.app
```

默认只监听：

```text
http://127.0.0.1:8080
```

## 页面结构

页面分为四个主要区域：

1. 顶部状态与操作区
2. 总览结果卡片区
3. 模块链结果与解释区
4. 右侧参数编辑区

其中：

- 顶部提供 `恢复示例参数` 与 `重新计算`
- 首屏优先展示 `worm output torque`、`rack force` 与四个轴承反力
- 模块链区按 `worm_mesh -> helical_mesh -> worm_support -> wheel_support` 展示
- 详情区可展开查看 `checks`、`assumptions` 和 `trace`

## 失败处理

当输入非法或计算失败时：

- 页面会显示错误信息
- 保留上一次成功结果
- 不会把结果区清空

## 已知说明

- 当前环境如果不允许 NiceGUI 创建进程池，应用会自动降级，仍可正常作为本地工作台运行
- 如果启动时看到第三方库的兼容性 warning，不影响当前工作台基础功能
