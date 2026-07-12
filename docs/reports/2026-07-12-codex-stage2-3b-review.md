# Codex 批次 2 / 3A / 3B 交付整体 Review 报告

日期：2026-07-12
Review 范围：`904c3a6..769c527`（30 个提交，27 个文件，约 +3679/-427 行）
方法：四路并行代码审查（计算/数据逻辑、UI 接线与状态、拓扑坐标/SVG、测试覆盖/规范）+ 真实浏览器（Playwright + Chrome）全功能走查。

## Summary

三批工作质量总体高，验收报告基本如实；核心计算数学（锚点坐标、视口矩阵、Δ% 公式、轴承载荷坐标系换算）经手工推导与实测全部正确。存在 5 个 P2 级缺陷，集中在表单提交时序与 `.epsmodel` 边界路径；最大结构性风险是约 600 行客户端 JS 无可重复回归防线。

## 验收声明核实

| 声明 | 核实结果 |
|---|---|
| 全量测试 341 passed | ✓ 实测一致 |
| 浏览器 0 console error | ✓ 走查全程 0 error / 0 warning |
| 缩放/fit/居中、`F`/`+`/`-` 快捷键 | ✓ 实测可用 |
| 选中详情（公式代入、校核报警 tab、局部系说明） | ✓ |
| 双击下钻 + 面包屑 + Esc 返回 | ✓ |
| Ctrl/⌘+K 命令面板筛选与居中 | ✓ |
| PIN 画布探针 | ✓ |
| 轴承 S0 警告上抛（徽章 + 轴详情 + 诊断计数） | ✓ 全链路一致（S0=0.39/0.21，诊断 4 条） |
| 工况保存 / A/B 对比 | ✓ 扭矩 ×20 → +1900.0%、F_net +1838.4%，线性一致 |
| Sweep 双 run 叠加、CSV | ✓ 图例两条、色板符合规范 |
| 导出面板（Markdown/JSON/CSV/SVG/.epsmodel） | ✓ 控件齐全 |

## P2 缺陷（按修复优先级排序）

### P2-1 表单 blur 与按钮 click 竞态（3A 遗留问题的真正根因）

`src/epsloadpath/ui/workbench_layout.py:100` + `src/epsloadpath/ui/app.py:1273`。
编辑左栏任意输入框后直接点击任何按钮时，事件序为 pointerdown → focusout → `form_commit` → 服务端 dirty 重算 + `render.refresh()`（整棵 DOM 替换）→ pointerup 落在已 detach 的旧按钮上，click 丢失。3A 报告"点恢复示例参数后文本框仍显示旧文本"实为恢复按钮从未执行（状态 chip 显示"已重新计算"而非"示例参数"）。影响面为左栏所有"编辑后直接点按钮"路径。
修复方向：focusout 提交延迟一帧并在 pointerdown 目标为按钮时先放行 click，或关键按钮改 pointerdown 触发。

### P2-2 残留 error_message 阻塞"保存当前工况"

`src/epsloadpath/ui/app.py:1283-1300`。`on_model_error`、`on_load_case` 失败、`on_enter_compare` 失败都会在保留有效求解态的同时写入 `error_message`，且仅在下次成功重算时清除。非 dirty 分支以 `candidate.error_message` 判定失败 → 载入损坏 `.epsmodel` 后（求解结果依然有效）不改输入直接保存被误拒。已实测复现。
修复方向：非 dirty 分支以"存在有效 `dual_result` 且 form_data == solved 快照"判定可保存。

### P2-3 对比 A 端点求解异常逃逸

`src/epsloadpath/ui/app.py:1352-1356` 只捕获 `(ValidationError, ValueError)`。`Stage1Input.torque_input_Nm` 无非负约束，负扭矩工况可经 `.epsmodel` 载入（非 active 工况仅 schema 校验）；选其为 A 进对比时抛 `UnsupportedConfigurationError`（已实测确认异常类型），逃出事件回调，无错误横幅、状态不更新。其余求解入口均为宽捕获，唯此处漏。

### P2-4 NaN 载入/导出不对称

`src/epsloadpath/ui/model_file.py:60` 裸 `json.loads` 接受 `NaN`/`Infinity` 字面量，无约束 float 字段放行 NaN，active 预求解"成功"后 49 个输出全为 NaN 且无报警展示；此后"保存模型"时 `json.dumps(allow_nan=False)` 抛裸 `ValueError`，`_download_model` 只捕获 `ModelFileError`，异常未处理。全链路已实测复现。
修复方向：`load_model` 用 `parse_constant` 拒绝非法字面量（或校验后加有限性检查）；`_download_model` 兜底捕获。

### P2-5 导出模型时脏工作副本静默覆盖同名快照

`src/epsloadpath/ui/model_file.py:44`（`dump_model`）：`merged[active_case_name] = deepcopy(active_form_data)`。表单为原地写 `state.form_data` 且 `active_case_name` 持续保持，"保存『基准』→ 改扭矩（未保存）→ 保存模型"导出文件中『基准』被脏值替换，无提示，重新导入后数据即错。
修复方向：导出时若 dirty 且 `active_case_name` 命中已保存工况，将工作副本另存独立条目或提示用户。

## P3 缺陷（择要）

接线/状态：

- Sweep run 以 `len(runs)+1` 编号，删除后新旧 run 重名，CSV 行归属无法区分（`app.py:1800`）
- Sweep 成功提示文案永不显示（成功路径提前 return，`app.py:1793`）；扫描参数下拉无 `on_change`，切换后小图滞留旧参数；载入 `.epsmodel` 后旧 sweep 曲线不清理会跨模型混叠
- 对比激活时覆盖保存 A 端点工况，缓存 A 快照不刷新且无过期提示；`on_load_case` 残留对比缓存（无可见影响）
- 同名工况保存静默覆盖，与模型导入的确认对话框行为不一致
- `.case-list` 开/闭标签由两个独立 `ui.html` 输出，浏览器自动闭合，包裹无效（`app.py:1849,1860`）
- 轴详图模式下按 `+`/`-` 经旧 DOM 闭包修改共享视口矩阵，返回拓扑后视口与离开时不一致（`workbench_layout.py:181-418`）
- 轴承型号匹配依赖文件系统大小写：macOS 通过校验的 `.epsmodel` 在大小写敏感部署上校验失败（`data/bearings/loader.py:11`）

视觉/UX（对照 CLAUDE.md Porsche 风格规范）：

- "载入模型 .epsmodel" 上传控件为 Quasar 默认蓝色样式，是最明显的风格破口
- 相邻块 Watch 探针互相重叠（避让仅考虑节点矩形，实测 `motor`+`BRG·L` 组合重叠，`topology.py:87-97`）
- `wheel_shaft` 的"x 轴向"文字与 BRG·L 轴承圆环重叠（默认场景即出现，`topology.py:462-473`）
- SVG 导出保真差距：轴承丢 FIX 红/FLT 灰与内圈双环；啮合标识导出为红框矩形（偏离规范"双水平线+无边框"）；图例、英文副标签不导出；数值非 monospace
- 按钮圆角 3px（规范要求 0）；Watch 空状态文案为英文；诊断条目"助力小齿轮轴BRG·L静安全"缺分隔空格

规范类：

- `sweep.py` docstring 声称 Plotly，实现是手写 SVG
- `case_store.py`、`topology_svg_export.py` 跨模块导入私有函数 `_format_value`
- 三份报告文件名日期 07-11 与内文 2026-07-12 不一致

## 测试防线评估

- **P1**：约 600 行客户端 JS（视口矩阵、键盘路由、命令面板、双击仲裁、表单提交桥）零自动化覆盖；148 处"源码子串"断言只防删不防错。交互层回归完全依赖一次性手工冒烟（产物已删）。P2-1 即此层产物。
- `app.py` `main()` 内 13 个承载事务语义的闭包无法单测；compare/cases/sweep/诊断的有状态渲染分支从未在测试中执行。
- `.epsmodel` 上传链路端到端未自动化（3B 报告已自认）。
- 正面：`topology_model` 校验（14 组畸形 JSON 实测全部正确拒绝）、`model_file`、轴承降级路径的纯函数测试质量扎实。

建议：将验收用 Playwright 冒烟固化为仓库内可重复脚本（覆盖 6-8 条主路径），边际收益高于补任何单测。

## 建议修复顺序

1. P2-1 blur/click 竞态（用户日常必踩）
2. P2-4 + P2-5（`.epsmodel` 数据完整性，静默丢数据最危险）
3. P2-2 + P2-3（错误路径健壮性，一并改掉窄捕获）
4. 上传控件配色 + 探针避让（可见度最高的视觉问题）
5. 固化浏览器回归脚本
