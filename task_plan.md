# 拓扑图修复任务计划

## 目标
- 基于评审结论修复 Stage1 拓扑图的主交互 bug。
- 统一拓扑展示与当前计算结果的真相源。
- 为 popup / drawer / watch 主链路补上回归测试，并完成独立 agent review。

## 阶段
| 状态 | 阶段 | 说明 |
|---|---|---|
| 已完成 | 1. 现状审计 | 已完成问题复现、代码审阅和风险报告 |
| 已完成 | 2. Spec / Plan | 已补 remediation spec 与 implementation plan |
| 已完成 | 3. TDD 修复 | 已完成 truth source、popup/drawer/watch 状态闭环与回归测试 |
| 已完成 | 4. 验证与复审 | 已完成测试回归、本地 UI smoke 与独立 agent review |

## 已知上下文
- 修复设计文档：`docs/superpowers/specs/2026-03-23-topology-remediation-design.md`
- 实施计划文档：`docs/superpowers/plans/2026-03-23-topology-remediation.md`
- 本轮只修 topology 主交互与数据真相源，不继续扩展 sweep/export。

## 错误与阻塞
| 问题 | 现象 | 后续动作 |
|---|---|---|
| 真实浏览器级回归仍缺失 | 当前验证主要是 Python 状态与 HTML/JS 合同测试 | 后续可补一条轻量 e2e smoke |
| drawer 内容仍混合 HTML 片段 | 外层容器已原生化，但 tab body 仍部分复用旧 HTML builder | 后续逐步组件化内容区 |
