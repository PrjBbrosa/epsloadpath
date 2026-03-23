# UI 布局精简与信息去重 Report

**Date:** 2026-03-23
**Branch:** `main`
**Commits:** 0 (未提交，工作区变更)
**Total Lines:** app.py 从 1039 行精简至 852 行（净减 187 行）

---

## 1. Objectives

前端页面存在大量信息重复：summary cards、block details、模块链结果三处展示相同数据，加上大块 hero 说明区域占据过多空间。目标是去重、精简布局、让拓扑图成为视觉焦点。

上一份报告（topology-remediation-closure）提到的 "`app.py` 仍是较大的聚合入口文件" 问题，本次通过删除冗余渲染函数和 CSS 得到缓解（减少 187 行）。

## 2. Deliverables

### 2.1 UI 层变更

| File | Lines | Description |
|------|-------|-------------|
| `src/epsloadpath/ui/app.py` | 852 (-187) | 删除 summary cards / block details / shaft diagrams 渲染函数和 CSS，hero 改为紧凑顶栏，布局改为三段式 |

### 2.2 测试

| File | Lines | Description |
|------|-------|-------------|
| `tests/ui/test_app_logic.py` | +12 | 保持 7 tests 全部通过，无新增测试（纯删除性重构） |
| `tests/ui/test_topology.py` | +4/-4 | 微调适配 |

## 3. 变更明细

### 3.1 删除的冗余区域

| 区域 | 原因 | 行数减少 |
|------|------|---------|
| Summary cards（蜗轮输出扭矩、齿条轴向力、4 个轴承反力卡片） | 值已在拓扑图 popup/drawer 中展示 | ~30 行函数 + ~25 行 CSS |
| Block details（电机、蜗轮啮合、蜗杆轴端口详情卡片） | 与模块链详情和拓扑 drawer 重复 | ~40 行函数 |
| Shaft diagrams（蜗杆轴布局、蜗轮轴布局 SVG） | 位置信息已在端口值中体现 | ~10 行函数 |
| Hero 大块说明区 + 工作台原则侧栏 | 纯文字说明无操作价值，占空间过大 | ~50 行函数 + ~40 行 CSS |

### 3.2 新增/重构

| 变更 | 说明 |
|------|------|
| 紧凑顶栏 `.hero-bar` | 一行式：标题 + 状态 chip + 恢复/重算按钮 |
| 参数表单横排 `.form-horizontal` | 4 个参数组（蜗杆啮合、齿条啮合、蜗杆支承、蜗轮支承）并排展示 |
| 模块链详情折叠 | `ui.expansion` 包裹，默认收起 |
| 三段式布局 | 顶栏+参数 → 拓扑图（全宽）→ 模块链详情（折叠） |

## 4. Key Technical Decisions

1. **删除而非隐藏**：summary cards / block details / shaft diagrams 直接删除代码，而非折叠隐藏。理由：拓扑图的 popup 和 drawer 已经是这些数据的唯一展示入口，保留多处入口增加维护负担且无信息增量。
2. **参数表单上移**：从拓扑图右侧纵向并排改为拓扑图上方横向排列。理由：纵向并排时表单过长导致右侧不平衡；横向排列后拓扑图获得全宽空间。
3. **模块链详情保留但折叠**：模块链结果含有 trace 推导过程和假设条件，这些是拓扑 drawer 中没有的深度信息，值得保留但不应默认展开。

## 5. Known Limitations

1. 参数表单横排在窄屏下可能拥挤（已添加响应式断点 `@media max-width:1100px` 降为 2 列）
2. `viewmodels.py` 中 `SummaryCard`、`ShaftDiagramSection`、`BlockDetail` 等数据类仍然存在但不再被 `app.py` 消费，后续可考虑清理
3. 相关 CSS（`.summary-grid`）被 block details 复用过，删除 block details 后该 CSS 可能无引用，但保留无害

## 6. Reflection

### What went well
- 每一步删除后立即跑测试验证，7 tests 始终全绿
- 渐进式重构：先删重复内容 → 再改布局 → 最后调整表单，每步都可独立验证

### What could be improved
- 应一并清理 `viewmodels.py` 中不再被消费的数据类和构建函数，避免死代码累积

### Recurring Issues
- `app.py` 膨胀问题在上一份报告中已提出，本次通过删除冗余减少了 187 行，但仍是单一聚合入口（852 行）。后续功能扩展时需继续拆分。

## 7. Next Steps

| Item | Scope |
|------|-------|
| 清理 viewmodels.py 死代码 | 删除不再被消费的 SummaryCard / ShaftDiagramSection / BlockDetail 及其构建函数 |
| 拓扑图视觉优化 | 拓扑图获得全宽后可考虑增大尺寸、优化 block 间距 |
| 浏览器级 E2E smoke | 验证新布局下 popup / drawer / watch 的实际交互 |
