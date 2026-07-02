# Coupling Body Component Library 任务报告

## Summary

完成 Phase B 到 Phase D：补齐耦合块基类、轴承/皮带/衬套/齿条组件库、双小齿轮共享齿条装配图，并将 Stage1 拓扑交互迁移到 DualPinion 结果视图。

## Scope

- `src/epsloadpath/core/coupling.py`: 新增 `CouplingBlock` 基类，统一耦合件双体载荷输出契约。
- `src/epsloadpath/modules/worm_gear_block.py`, `src/epsloadpath/modules/helical_rack_block.py`: 现有蜗杆蜗轮和齿轮齿条 block 继承 `CouplingBlock`，并保留既有计算路径。
- `src/epsloadpath/modules/helical_rack.py`, `src/epsloadpath/schemas/inputs.py`, `src/epsloadpath/schemas/outputs.py`: 新增 `RackLoad`、齿条啮合 U 位置和齿条载荷输出。
- `src/epsloadpath/data/bearings/`, `src/epsloadpath/schemas/bearing_data.py`: 新增轴承参数 JSON 库、数据 schema 和 e/Y 插值加载器。
- `src/epsloadpath/modules/bearing.py`: 新增 `BearingBlock`，覆盖等效动载荷、L10/L10h 和 S0 校核。
- `src/epsloadpath/modules/belt_drive.py`: 新增 `BeltDriveBlock`，覆盖 capstan 张力、两轴载荷和打滑裕度。
- `src/epsloadpath/modules/bushing.py`: 新增 `BushingBlock`，覆盖三向线性刚度、预紧和线性区报警。
- `src/epsloadpath/assemblies/rack_support.py`, `src/epsloadpath/modules/rack.py`: 新增齿条双支承静力求解与 `RackBlock`。
- `src/epsloadpath/schemas/dual_pinion.py`, `src/epsloadpath/assemblies/dual_pinion_graph.py`: 新增双小齿轮装配输入/结果 schema 和共享齿条装配执行图。
- `src/epsloadpath/ui/app.py`, `src/epsloadpath/ui/topology.py`, `src/epsloadpath/ui/topology_interaction.py`: 拓扑 UI 新增输入小齿轮路径和齿条真实交互，popup/drawer 使用 DualPinion 装配结果。
- `tests/`: 补充 core、data、modules、assemblies、schemas、ui 回归测试；新增 `minimal_dual_pinion_input` fixture。

## Architecture Decisions

- `CouplingBlock` 只承载双体耦合件的共同端口语义，不重写 worm/helical 的物理计算，避免把现有可信公式移入新抽象。
- 齿轮齿条啮合新增 `RackLoad`，将 pinion 切向/轴向/径向力映射到齿条 U/V/W 坐标，齿条装配层只消费结构化载荷，不再解析啮合模块内部中间量。
- 轴承数据库采用 JSON + Pydantic schema，并在加载器中处理 e/Y 表插值与边界钳制；计算模块通过加载器读取参数，保证参数来源可追溯。
- `RackBlock` 先实现双支承静力平衡和多啮合载荷叠加，不引入齿条柔性、弯矩图或固定-固定静不定模型。
- 双小齿轮装配图显式生成 `driver_input`、`input_pinion_mesh`、`input_pinion_shaft`、`motor`、`worm_mesh`、`worm_shaft`、`wheel_shaft`、`assist_pinion_mesh`、`rack` 的 `BlockResult` 字典，再适配为 `DualPinionResult`。
- UI 拓扑交互以 DualPinion 装配结果为单一真相源；旧 Stage1 结果仍保留用于既有表单摘要和模块链视图，避免在本轮 UI 迁移中扩大到非拓扑区域。
- C3 轴承寿命接入装配是 plan 明确标注的可选增量，本轮未接入；`BearingBlock` 已独立可用，后续可把轴支承反力连接进轴承寿命计算。

## Verification

- Phase B 末尾全量：`PYTHONPATH=src .venv/bin/python -m pytest tests/ -v`，172 passed。
- Phase C 末尾全量：`PYTHONPATH=src .venv/bin/python -m pytest tests/ -v`，176 passed。
- D3 UI + 全量组合回归：`PYTHONPATH=src .venv/bin/python -m pytest tests/ui/ tests/ -v`，179 passed。
- D3 精确全量回归：`PYTHONPATH=src .venv/bin/python -m pytest tests/ -v`，179 passed。
- UI smoke：`PYTHONPATH=src .venv/bin/python -m epsloadpath.ui.app` 启动 NiceGUI，日志显示 `NiceGUI ready to go on http://127.0.0.1:8080`。
- 浏览器 smoke：Playwright 打开 `http://127.0.0.1:8080/`，页面标题为 `EPS Stage1 Workbench`；齿条点击出现 `Rack · 齿条` popup 和 `Fnet 5,554.15 N`；输入小齿轮轴双击打开 drawer，输入表显示来自 `input_pinion_mesh.shaft_load` 的载荷和支承配置。

## Remaining Work

- 可选 C3：把 `input_pinion_shaft`、`worm_shaft`、`wheel_shaft` 的支承反力接入 `BearingBlock`，形成装配级轴承寿命结果。
- 后续若要做齿条柔性、弯矩图或固定-固定齿条支承，需要新增装配级未知量和位移协调残差。
- 后续可逐步把非拓扑区域的 Stage1 摘要/模块链详情也迁移到 DualPinion 数据模型，但本轮保持兼容以降低 UI 回归风险。
