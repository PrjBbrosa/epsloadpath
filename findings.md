# 拓扑图评审发现

## 当前发现
- `src/epsloadpath/ui/app.py` 中拓扑交互主链路为 `ui.html(topology) -> hidden bridge element -> bridge.on("block_event")`。单击会更新 `popup_container`，但双击分支只调用 `_on_block_dblclick()`；该函数当前直接 `return None`，详情抽屉完全未落地。
- `src/epsloadpath/ui/block_popup.py`、`src/epsloadpath/ui/detail_drawer.py`、`src/epsloadpath/ui/watch_panel.py` 都输出了 `Pin` / `data-watch` / `data-unpin` 按钮或属性，但仓库内没有任何对应事件绑定；`WatchPanelState.add_item/remove_item/refresh` 也未在 `app.py` 中被调用，Watch Panel 功能实际上未接通。
- `src/epsloadpath/ui/app.py:_extract_block_values()` 将 `state.result.worm_mesh.worm_load.force_x_N` 映射为 `worm_shaft.torque_Nm`，导致拓扑图以 `Nm` 单位显示力值，属于直接的数据语义错误。
- `src/epsloadpath/ui/viewmodels.py:build_stage1_workbench_view()` 会重新调用 `build_stage1_graph()` 生成 block 详情；但 `build_stage1_graph()` 只接收 motor torque/speed，其余蜗杆/齿条/支承参数均为硬编码。结果是当表单修改几何或支承参数后，`result` 与 `block_details` 可能来自两套不同输入。
- 实测证据：将 `worm_pitch_diameter_mm` 从默认值改为 `40.0` 后，`calculate_stage1_assembly()` 的 `worm_load.force_x_N` 为 `1492.82`，而 `view.block_details` 中 `worm_shaft_load.force_x_N` 仍显示 `2985.64`，说明展示层确实复用了硬编码 graph 值而非当前求解结果。
- 全量测试 `105 passed`，但 UI 测试主要验证 HTML/JS 字符串存在，不覆盖 DOM 交互、桥接事件、重渲染后绑定、Pin/Watch/Drawer 闭环，因此无法发现上述真实交互缺陷。

## 修复后状态
- 以上 `P0/P1` 主链路问题本轮已完成修复：
  - `app.py` 已接通 popup / drawer / watch 的状态闭环。
  - `viewmodels.py` 与拓扑交互层统一消费当前 `Stage1Input` + `Stage1Result` 真相源。
  - `worm_shaft` 的拓扑值已改为 `fa_N`，不再把力值包成扭矩单位。
  - background click 已支持关闭 popup / drawer，且不会误伤 popup 自身内容点击。
  - drawer/watch 的 Pin label 已去冲突，左右支承同名反力可以同时观察。
- 新增/扩展测试后，`pytest tests/ui -q` 为 `40 passed`，`pytest -q` 为 `120 passed`。

## 剩余风险
- 当前验证仍以 Python 侧和字符串级契约为主，虽然已经补到状态与 reducer 层，但还没有浏览器驱动级的真实 DOM 点击录制；后续若继续扩展 topology 交互，建议补一次真实浏览器 smoke/E2E。
- `src/epsloadpath/ui/app.py` 仍然是较大的聚合入口文件，虽然状态边界已经清晰很多，但后续若继续加 sweep/export/更多 drawer 逻辑，最好再拆一层 view/controller 模块，避免重新膨胀。

## 修复后状态
- popup / drawer / watch 主链路已改为 Python 状态驱动，`app.py` 不再依赖 HTML 字符串里的 `data-watch` / `data-unpin` 假按钮。
- topology block 值、popup、drawer、watch refresh、block details 统一基于当前 `Stage1Input + Stage1Result` 构造，不再复用默认 graph 参数。
- Watch Panel 在 `recalculate` / `reset` 后会基于当前结果刷新，缺失值显示 `—`，不会炸页面。
- reducer 已支持 `background` 关闭，以及同一 block 重复点击/双击时 toggle 收起，交互闭环比初始评审状态完整。

## 剩余风险
- 当前 UI 回归仍是 Python 侧状态与 HTML/JS 合同测试，没有接入真实浏览器级点击自动化；如果后续 topology DOM 结构或 NiceGUI 渲染时序变化，仍建议补一个轻量 e2e smoke。
- `detail_drawer.py` 仍保留部分 HTML 片段生成逻辑，本轮只是把外层交互容器改成 NiceGUI 原生组件；后续若要继续增强 drawer 交互，最好进一步把 tab body 也逐步组件化。
