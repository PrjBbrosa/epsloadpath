# Agent Memory

## Lessons Learned

- 该项目目录位于外层 git 根 `/Users/donghang` 下，所有 `git status`、`git add`、`git commit` 都要限制在 `EPSloadPath/` 相关路径内，避免把外层脏改动和用户主目录文件卷进来。
- 这个仓库当前的本地 UI smoke run 入口是 `PYTHONPATH=src python3 -m epsloadpath.ui.app`；在没有安装为可执行包之前，不要默认 `python -m` 或裸模块导入路径能工作。
- `Stage1` 本地工作台默认只面向单用户，因此服务默认绑定 `127.0.0.1`；不要为了未来扩展，提前把它改回 `0.0.0.0`。
- 当前环境下 NiceGUI 可能因为 `ProcessPoolExecutor` 权限失败而无法启动，`src/epsloadpath/ui/app.py` 已做降级兼容；后续如果升级 NiceGUI 或调整运行方式，要重新验证这条兼容逻辑是否仍然需要。
- 这个仓库里的拓扑 UI 不能再依赖“HTML/JS 字符串存在”式测试来宣称交互可用；涉及 `ui.html()`、`ui.run_javascript()`、bridge `$emit` 的功能，必须补页面级闭环验证。
- `Stage1WorkbenchView`、拓扑 block 值和详情抽屉必须共享同一份 `Stage1Input` / `Stage1Result` 真相源；不要再通过 `build_stage1_graph()` 的默认硬编码参数二次生成展示数据，否则 UI 会和真实计算脱节。
- 当 `ui.html()` 拓扑容器里叠加 NiceGUI 原生 popup/overlay 时，background close 逻辑必须显式排除这些 overlay（例如 `.topology-popup`），否则用户点 popup 内容会被误判为空白区点击。
- 如果拓扑图里同时存在真实交互节点和纯示意结构节点，background close 判定也必须排除纯示意节点（例如 `[data-node]`）；否则用户点击结构节点会意外关闭 popup / drawer。
- Watch Panel 的去重键必须使用完整语义路径（如 `block.output.field`），不要只用子字段名；轴左右支承这种重复结构很容易因为 label 冲突导致观测点被错误合并。
- 当固定拓扑画布明显变宽时，不要假设页面总有足够横向空间；`topology-container` 之类的宿主容器要提前提供 `overflow-x: auto` 的兜底，否则窄视口会直接裁切图面。
- 调整固定拓扑布局时，不要只靠截图主观挪坐标；先把关键组件的 `left/top/width/height` 关系转成最小几何约束测试（例如最小净距、禁止垂向重叠），再改坐标，回归效率会高很多。
