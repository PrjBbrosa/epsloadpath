# Phase A 组件接口审计报告

## Summary

完成 Phase A 端口类型细化、现有 block 端口迁移、支承布置不支持异常显式化，并复核 worm/helical/shaft_support 的当前静力传递关系未发现需扩展修复的数学 bug。

## Scope

- `src/epsloadpath/core/ports.py`: 新增端口物理量类型，并禁止 `DIAGNOSTIC` 端口参与图连接。
- `src/epsloadpath/core/errors.py`: 新增 `PortMismatchError` 与 `UnsupportedConfigurationError` 项目级异常。
- `src/epsloadpath/assemblies/graph.py`: 在 `add_connection` 阶段校验已注册 block 的端口存在性、方向和物理量类型。
- `src/epsloadpath/assemblies/shaft_support.py`: 将暂不支持的支承布置改为抛出 `UnsupportedConfigurationError`。
- `src/epsloadpath/modules/motor.py`: 将扭矩端口迁移为 `TORQUE`，转速端口迁移为 `SPEED`。
- `src/epsloadpath/modules/worm_gear_block.py`: 将 `params` 端口迁移为 `CONFIG`。
- `src/epsloadpath/modules/helical_rack_block.py`: 将 `params` 端口迁移为 `CONFIG`，`rack_force_N` 迁移为 `FORCE`。
- `src/epsloadpath/modules/shaft.py`: 将 `support_config` 迁移为 `CONFIG`，`checks` 迁移为 `DIAGNOSTIC`；`loads`、轴承反力端口保持原类型。
- 相关测试文件：补充端口类型、连线校验和不支持支承布置的回归测试。

## Architecture Decisions

- `SCALAR` 保留为无单位派生指标兜底，不再承载转速、力、配置或 checks。配置输入统一用 `CONFIG`，诊断输出统一用 `DIAGNOSTIC`，普通一维力输出用 `FORCE`，转速用 `SPEED`。
- 图连线校验只在两端 block 均已注册时执行；任一 block 尚未注册时保持既有宽松行为，避免改变当前装配构建顺序的兼容性。
- `DIAGNOSTIC` 端口只用于展示和审计数据，不进入物理信号图，因此即使两端都是 `DIAGNOSTIC` 也不可连接。
- worm/helical/shaft_support 的数学传递在当前静态模型内自洽：啮合模块将齿面力折算为轴线集中力，并通过 `moment_y_Nmm` 表示轴向力在分度圆半径处产生的附加弯矩；`shaft_support` 再分别用 `moment_y_Nmm` 和 `moment_z_Nmm` 参与两平面平衡残差。
- 当前啮合模块没有设置 `moment_z_Nmm` 是物理建模选择，不是遗漏修复项：现有偏心弯矩来源由坐标约定落在 y 轴弯矩，z 轴弯矩保持 0。
- `ShaftBlock` 只做两轴承支承静力平衡，不做扭转分析；扭矩仍沿 motor/worm/helical 等 block 的独立信号路径传递，不并入 `ShaftBlock.loads`。
- `shaft_support._solve_axial_reactions` 当前只支持 LR/RL 定-浮布置，其他布置显式抛出项目级 `UnsupportedConfigurationError`，为后续 Phase 的新支承模型留下清晰边界。

## Verification

- 红测：`PYTHONPATH=src "$TEST_PY" -m pytest tests/core/test_ports.py -v` 在新增枚举缺失时出现 4 个预期失败。
- 绿测：`PYTHONPATH=src "$TEST_PY" -m pytest tests/core/test_ports.py -v` 通过，8 passed。
- 红测：`PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_graph.py::test_add_connection_rejects_type_mismatch -v` 在未校验连线时出现预期失败。
- 绿测：`PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_graph.py -v` 通过，6 passed。
- 红测：`PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_motor.py tests/modules/test_shaft.py tests/modules/test_worm_gear_block.py tests/modules/test_helical_rack_block.py -v` 在旧 `SCALAR` 端口下出现 4 个预期失败。
- 红测：`PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_shaft_support.py::test_support_solver_rejects_unsupported_arrangement -v` 在 `UnsupportedConfigurationError` 缺失时出现预期导入失败。
- 绿测：`PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_motor.py tests/modules/test_shaft.py tests/modules/test_worm_gear_block.py tests/modules/test_helical_rack_block.py -v` 通过，17 passed。
- 绿测：`PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_shaft_support.py::test_support_solver_rejects_unsupported_arrangement -v` 通过，1 passed。

## Remaining Work

- Phase A 到此停止，不进入 Phase B。
- 后续如要支持固定-固定、浮-浮或更复杂轴承布置，需要在装配级残差中显式增加未知量、约束和位移协调条件。
- 后续如要做扭转分析，应建立独立扭转载荷/刚度/角位移通道，不应把扭矩隐式塞入当前 `ShaftBlock.loads` 的弯曲支承求解。
