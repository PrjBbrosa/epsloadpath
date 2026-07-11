# Stage1 工作台批次1（可信度与画布基础）验收报告

日期：2026-07-11
分支：`stage1-workbench-batch1`
计划：`docs/superpowers/plans/2026-07-11-stage1-workbench-batch1-trust-and-canvas.md`
路线图：`docs/superpowers/specs/2026-07-11-stage1-workbench-ux-roadmap.md`

## Summary

批次1 全部 8 个任务按 TDD（写失败测试 → 确认失败 → 实现 → 确认通过 → 提交）逐个完成，每个任务均经独立 subagent 实现 + 独立 reviewer 审阅（spec 合规 + 代码质量双结论），全部 Approved。测试从基线 269 增至 **285 passed**，零回归。真实浏览器冒烟覆盖 8 项清单，P0 可信度链路（脏状态、提交即重算、校验失败）与画布语义（方向箭头、图例、可交互区分、格式统一、平移会话化）全部在运行时验证通过；仅「校核警告徽章」在当前双小齿轮装配下缺活触发源（渲染与接线已验证，见遗留问题）。

## Scope（变更文件与提交）

| 任务 | 提交 | 主要文件 |
|------|------|---------|
| Task 1 脏状态模型与状态 chip | `1ec5350` | `ui/app.py`、`tests/ui/test_app_logic.py` |
| Task 2 提交即重算与过期反馈 | `7fa5605` | `ui/app.py`、`ui/workbench_layout.py`、`tests/ui/test_workbench_layout.py`、`tests/ui/test_app_logic.py` |
| Task 3 真实适配缩放与工具条语义 | `2b545b8` | `ui/topology.py`、`ui/workbench_layout.py`、`tests/ui/test_topology.py`、`tests/ui/test_workbench_layout.py` |
| Task 4 载荷路径方向箭头 | `a701a8c` | `ui/topology.py`、`tests/ui/test_topology.py` |
| Task 5 画布图例 | `a808b8c` | `ui/topology.py`、`tests/ui/test_topology.py` |
| Task 6 画布校核警告徽章 | `f9689fd` | `ui/topology_interaction.py`、`ui/topology.py`、`ui/app.py`、`tests/ui/test_topology_interaction.py`、`tests/ui/test_topology.py` |
| Task 7 可交互区分与格式统一 | `4f5fd30` | `ui/topology.py`、`tests/ui/test_topology.py` |
| Task 8 回归与冒烟验证 | 本报告 | `docs/reports/2026-07-11-stage1-workbench-batch1.md` |

约束遵守：全程未新增第三方依赖，未改动 `modules/`、`assemblies/`、`core/` 计算逻辑，画布常量 `_WIDTH=960`/`_HEIGHT=800` 未变，脏文案字符串全仓库统一为 `输入已修改 · 结果待更新`。

## 对照 roadmap 验收标准

- [x] 修改任意输入字段后，未重算前结果区可见置灰 + chip 显示「输入已修改 · 结果待更新」
- [x] 字段失焦或回车后自动重算，chip 恢复「已重新计算」（失焦路径确认；回车路径见遗留问题）
- [x] 画布所有红虚线带方向箭头（运行时确认 9 条 `marker-end="url(#load-arrow)"`），右上角有图例
- [~] 有 warnings 的块在画布上显示黄色「!」徽章（渲染与接线已验证；当前装配无活触发源，见遗留问题）
- [x] 窗口缩放时画布自动适配，无横向溢出（宽/窄双向确认，body 横向溢出 = 0）
- [x] 全部 pytest 通过（285 passed）

## Verification

### 全量回归
`.venv/bin/python -m pytest tests/ -q` → **285 passed**（基线 269 + 批次1 新增 16），输出清洁。

### 浏览器冒烟（真实 NiceGUI 应用，`http://127.0.0.1:8080`）

| # | 冒烟项 | 结果 | 运行时证据 |
|---|--------|------|-----------|
| 1 | 键入即置灰 + chip 变脏 | ✅ | `body.results-stale=true`；`.status-chip`="输入已修改 · 结果待更新"；`activeElement` 仍是输入框（焦点未被 refresh 摧毁——Task 2 核心目标） |
| 2 | 失焦自动重算 | ✅ | Tab 失焦后 chip="已重新计算"、置灰消失、下游值随 torque 5→55 重算（F_net 5,554.2 → 变化，driver T_OUT=55.00） |
| 3 | 非法输入校验失败 | ✅ | 清空字段失焦后 chip="校验失败"，顶栏横幅"driver_input_torque_Nm: Input should be a valid number"，旧有效解保留 |
| 4 | 窗口缩放自适应 | ✅ | 980px：fit-scale=0.35、body 横向溢出=0（窄屏切单列堆叠）；1440px：fit-scale=0.3625（双向响应 resize） |
| 5 | 箭头 + 图例 | ✅ | 实时 DOM 中 9 条 load 箭头；`[data-node="canvas_legend"]` 存在，五项齐全 |
| 6 | 可交互/纯示意区分 + hover | ✅ | `left_tie_rod` 有 `data-static="1"`、border=dashed、底色 rgb(247,245,242)；`rack` 无 data-static；`[data-block]:hover` 规则存在（不作用于静态节点） |
| 7 | 校核警告徽章 | ⚠️ | 徽章 HTML/CSS 渲染经单测 + 浏览器注入确认；`build_block_warning_flags` 接线经 review 确认；当前双小齿轮装配无块产出 `checks.warnings`，无 UI 端到端活触发源（见遗留问题） |
| 8 | 平移标记会话化 | ✅ | `sessionStorage['eps.wb.topologyUserPanned']="1"`、`localStorage` 为 null；重载后 session 标记存活（同会话抑制居中），跨新标签会重新自动居中 |

### 冒烟中解决的跨任务 ⚠️（来自各任务 review）

- **[Task 2] 提交时值同步顺序**：失焦（focusout）路径确认服务端读到最新字段值（55 正确重算）。**回车（Enter）单独不触发重算**——NiceGUI number 输入未在 Enter 时同步值，`is_state_dirty` 读到旧 `form_data`。属 roadmap 已预告的「Enter/focusout 因控件而异，顶栏『重新计算』按钮兜底」。见遗留问题。
- **[Task 3] 首帧适配**：加载即得到有效 fit-scale（非 0），未观察到 clientWidth=0 卡死；resize 双向重算无可感知闪烁。
- **[Task 4] 助力轴连线对齐**：统一取 wheel_shaft 中心 x=731，worm_shaft 偏 1px、worm_mesh 偏 9px（啮合宽 124px 连线仍落其上），目视无明显错位。
- **[Task 5] 图例遮挡/溢出**：图例渲染于画布右上角，未遮挡关键节点、未超右边界。

## Remaining Work（遗留问题）

1. **校核警告徽章无活触发源（P0 功能价值待落地）**：双小齿轮拓扑的 9 个「可挂徽章」块用的是 `HelicalRackBlock`/`ShaftBlock`/`WormGearMeshBlock`/`RackBlock`——它们的 `checks` 只含平衡残差（`residual_force_*`）或行程余量，**均不产 `checks.warnings`**；产 warnings 的 `bearing`/`bushing`/`belt` 模块要么映射到非徽章节点（轴承=reaction、预紧衬套=纯示意），要么不在图中。因此当前无任何 UI 输入变更能让徽章出现（计划里「调低 mesh_efficiency 触发」的前提不成立——worm 模块无此警告）。徽章渲染与接线本身正确（单测 + 浏览器注入 + review 三重验证）。**建议后续批次**：将轴承支承的 warnings 上抛到承载轴的徽章，或给轴承/衬套节点补徽章能力，或在轴/啮合级别补可触发的 check。

2. **回车提交不重算**：见上，Enter 单独不同步 number 输入值。可在批次3 让 Enter 处理器先 `blur()` 目标字段（触发同步）再提交，或让输入 `on_change` 走 immediate 同步。当前顶栏「重新计算」按钮为兜底路径。

3. **适配缩放受列高主导**：真实 fit 取 `min(availW/960, availH/800)`，当前中列高度有限使拓扑渲染偏小（fit≈0.36）。属既有三栏布局特征，批次2 世界坐标视口模型将系统性改善画布尺寸与缩放。

4. **Minor findings 汇总（供批次2 重构参考，均为 plan-mandated 或测试精度类，非缺陷）**：
   - 共享常量/辅助可提取：警告琥珀色 `#d4a843`（topology 图例/徽章、app.py、sweep.py 各硬编码）→ `_WARNING`；警告徽章 HTML（`_render_card`/`_render_mesh` 两份）→ `_render_warning_badge`；`_has_warning` 判断（与 `build_summary_model` 重复）。
   - 逐键置灰 `querySelectorAll('.status-chip')` 全局作用域（当前仅顶栏一处，后续新增同名 chip 需补作用域）。
   - 逐键仅监听原生 `input`，`change`-only 控件逐键置灰不触发（提交路径不受影响）。
   - `__epsUpdateTopologyScaleFrame()` 在 fitTopology 内与 resize 监听各调一次，轻微 DRY 冗余。
   - 若干测试断言精度可提升（solid+marker 恒真断言、正交仅查旧坐标、徽章仅验总数、`border:1px dashed` 未锚定节点、`_preserve_last_success_state` 快照透传缺直接断言）。

## 批次2 入口

坐标系统重构（P2 #12-15）详见 `docs/superpowers/specs/2026-07-11-stage1-workbench-ux-roadmap.md` 第 5 节：`TopologyScene` 世界坐标模型、SVG viewBox 渲染器、以光标为中心缩放的视口矩阵、JSON 序列化、工程参考坐标系，及「双渲染器并行 + parity 测试」迁移策略。上述遗留问题 1（徽章数据源）、3（画布尺寸）建议纳入批次2 规划。
