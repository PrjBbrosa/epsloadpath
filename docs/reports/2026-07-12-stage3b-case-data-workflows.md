# 批次 3B 工况与数据工作流验收报告

日期：2026-07-12

> 文件名修订：原文件名为 `2026-07-11-…`。经核查该报告对应验收提交（`docs: record stage3b workflow acceptance` 及 `docs: update stage3b bearing validation acceptance`）的真实提交日期均为 2026-07-12，故以真实验收日期统一为 `2026-07-12-…`。

## Summary

已完成会话内命名工况、A/B 对比、Sweep 多 run/CSV、诊断面板和 `.epsmodel` v1 的完整工作流。

## Scope

- `src/epsloadpath/ui/case_store.py`：命名快照、删除及 A/B 数值格式化纯函数。
- `src/epsloadpath/ui/app.py`：工况/对比状态、Sweep run 管理、诊断与模型文件 UI 接线，以及轴承型号可选输入。
- `src/epsloadpath/ui/sweep.py`：`SweepRun`、同 x 参数多 run SVG 小图与 CSV。
- `src/epsloadpath/ui/topology_interaction.py`：A/B 拓扑指标与诊断模型。
- `src/epsloadpath/ui/topology.py`：接受预格式化 A/B 指标字符串。
- `src/epsloadpath/ui/model_file.py`：`.epsmodel` v1 严格序列化、scene 等价校验与全量 case 校验。
- `tests/ui/`：工况、Sweep、诊断、模型文件及 UI 接线测试。

## Architecture Decisions

- 进入对比时只对保存的 A 快照求解一次并缓存在 `WorkbenchState`；当前实时 B 复用工作台结果，渲染不重复求解。
- Sweep 继续使用既有手写 SVG。仅相同 `param_path` 且可见的 run 可叠加；每个输出字段独立小图，避免混用横坐标。
- `.epsmodel` v1 的 `scene` 只作前向兼容占位，但仍通过 `scene_from_json` 严格解析并与内置 scene 全等比较。所有 cases 在任何状态写入前完成 schema 校验，active case 预求解成功后才原子提交。
- 覆盖已有 cases 时使用 `ui.dialog` 明确确认；损坏、scene 不一致、非 active case 非法或 active 求解失败均保留原计算/工况状态，并显示失败信息。
- `BearingSpec.designation` 只接受本地参数库已知型号；展示层仍对历史或绕过 schema 的未知型号降级为带 `BRG` 来源的“不可识别型号”警告，避免页面渲染中断。

## Verification

- 全量回归：`PYTHONPATH=src /Users/donghang/Documents/Codex/EPSloadPath/.venv/bin/python -m pytest -q` → `341 passed`。
- 静态检查：`git diff --check` 通过。
- 浏览器冒烟（NiceGUI 本地服务 + headed Playwright）：
  - 保存「基准」→ 修改扭矩→保存「高载」→ A/B 对比：顶栏徽标、画布 `A → B (Δ%)` 指标与实时 B 工作副本均正确；删除对比端点后自动退出。
  - 同一 x 参数连续执行两次 Sweep：`motor.output_torque_Nm`、`rack.net_travel_force_N`、`worm_mesh.output_torque_Nm` 三张小图各含两条 run 图例；隐藏第 2 条后各图仅保留第 1 条。
  - 轴承型号为 `6205` 时把扭矩升至 `200 Nm`：诊断计数为 4，条目明确显示 `BRG·L` / `BRG·R` 与静安全 S0 警告；恢复示例后计数消失。
  - 导出面板展示「保存模型 `.epsmodel`」、载入控件和覆盖确认对话框；模型 round-trip、损坏 JSON、scene 不一致、非法非 active case 的原子性由 `test_model_file.py` 覆盖。
  - 浏览器控制台：`0` errors，`0` warnings。

## Remaining Work

- 浏览器自动化未直接消费下载后的本地 `.epsmodel` 文件；该文件格式、导入原子性与错误分支已由模型文件单元测试覆盖，实际文件选择器可在手工验收时补一轮。
