# 双小齿轮 EPS 拓扑实现计划

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 Stage1 工作台中的拓扑图改造成 Porsche Engineering 风格的双小齿轮 EPS 视图，同时保留现有真实节点的交互能力。

**Architecture:** 保持 `Stage1` 底层求解与现有 block id 不变，只重写 `ui/topology.py` 的固定布局与 `ui/topology_interaction.py` 的 UI 语义映射。新增结构节点只进入 HTML 视图层，通过 `data-node` 表达存在感，不进入 popup / drawer / watch。

**Tech Stack:** Python 3.11+, NiceGUI, pytest

---

## Chunk 1: 拓扑渲染合同

### Task 1: 为双小齿轮布局写失败测试

**Files:**
- Modify: `tests/ui/test_topology.py`

- [ ] **Step 1: 写失败测试，锁定双小齿轮视图的节点合同**

```python
def test_topology_html_contains_interactive_and_structural_nodes():
    html = render_topology_html(block_values={})
    assert 'data-block="motor"' in html
    assert 'data-node="input_pinion_shaft"' in html
    assert 'data-node="left_tie_rod"' in html
    assert 'data-node="rack_preload_left"' in html
```

- [ ] **Step 2: 运行测试，确认它先失败**

Run: `pytest tests/ui/test_topology.py -q`
Expected: FAIL，新增 `data-node` 不存在

- [ ] **Step 3: 再写失败测试，锁定示意节点不参与交互**

```python
def test_topology_html_structural_nodes_are_not_clickable_blocks():
    html = render_topology_html(block_values={})
    assert 'data-node="input_pinion_shaft"' in html
    assert 'data-block="input_pinion_shaft"' not in html
```

- [ ] **Step 4: 运行测试，确认继续失败在预期位置**

Run: `pytest tests/ui/test_topology.py -q`
Expected: FAIL，仍因布局未实现

- [ ] **Step 5: 提交前不要修改生产代码以外的文件**

说明: 下一任务才实现 `src/epsloadpath/ui/topology.py`

### Task 2: 最小实现双小齿轮拓扑 HTML

**Files:**
- Modify: `src/epsloadpath/ui/topology.py`
- Test: `tests/ui/test_topology.py`

- [ ] **Step 1: 重写布局常量和渲染 helper**

实现要点:

```python
def _render_card(..., interactive: bool = True, node_id: str | None = None) -> str:
    ...
```

要求:
- 所有节点输出 `data-node`
- 仅真实节点输出 `data-block`
- bearing 改成矩形工程块

- [ ] **Step 2: 按 spec 实现双路径固定布局**

要求:
- 左侧输入 pinion 路径
- 右侧助力路径
- 底部齿条、拉杆、预紧衬套
- 结构连接与红色虚线语义分开

- [ ] **Step 3: 运行测试确认通过**

Run: `pytest tests/ui/test_topology.py -q`
Expected: PASS

- [ ] **Step 4: 做一次最小清理**

要求:
- 删除旧布局注释中与新结构明显不符的 ASCII 图
- 保持 helper 边界清晰

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/topology.py tests/ui/test_topology.py
git commit -m "feat: render dual-pinion topology layout"
```

## Chunk 2: 交互语义映射

### Task 3: 为 UI 语义更新写失败测试

**Files:**
- Modify: `tests/ui/test_topology_interaction.py`

- [ ] **Step 1: 写失败测试，锁定新命名**

```python
def test_build_drawer_model_uses_dual_pinion_titles():
    input_data = build_default_stage1_input()
    result = calculate_stage1_assembly(input_data)

    drawer = build_drawer_model("wheel_shaft", input_data, result)

    assert drawer.title == "助力小齿轮轴"
```

- [ ] **Step 2: 写失败测试，锁定 `worm_mesh` 的新标题**

```python
def test_build_drawer_model_renames_worm_mesh_for_dual_pinion_view():
    ...
    assert drawer.title == "蜗杆蜗轮副"
```

- [ ] **Step 3: 运行测试确认失败**

Run: `pytest tests/ui/test_topology_interaction.py -q`
Expected: FAIL，标题仍是旧命名

### Task 4: 实现新语义映射与 popup 锚点

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`
- Test: `tests/ui/test_topology_interaction.py`
- Optional Verify: `tests/ui/test_app_logic.py`

- [ ] **Step 1: 更新 `BLOCK_TITLES`**

要求:
- `wheel_shaft` → `助力小齿轮轴`
- `worm_mesh` → `蜗杆蜗轮副`
- `helical_rack` → `助力齿轮齿条啮合`

- [ ] **Step 2: 重排 `POPUP_ANCHORS`**

要求:
- 锚点贴近新布局中的 `motor`、`rack` 和四个真实 bearing
- 不新增示意节点 popup

- [ ] **Step 3: 运行定向测试**

Run: `pytest tests/ui/test_topology_interaction.py tests/ui/test_app_logic.py -q`
Expected: PASS

- [ ] **Step 4: 如有必要，补一个忽略示意节点点击的回归测试**

```python
def test_reduce_topology_event_ignores_structural_nodes():
    state = TopologySelectionState()
    next_state = reduce_topology_event(state, block_id="input_pinion_shaft", click_type="click")
    assert next_state == state
```

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/topology_interaction.py tests/ui/test_topology_interaction.py tests/ui/test_app_logic.py
git commit -m "refactor: align topology labels with dual-pinion view"
```

## Chunk 3: 整体验证

### Task 5: 跑回归并人工检查 HTML 结果

**Files:**
- Verify: `src/epsloadpath/ui/topology.py`
- Verify: `src/epsloadpath/ui/topology_interaction.py`
- Verify: `tests/ui/test_topology.py`
- Verify: `tests/ui/test_topology_interaction.py`
- Verify: `tests/ui/test_app_logic.py`

- [ ] **Step 1: 跑 UI 相关测试**

Run: `pytest tests/ui/test_topology.py tests/ui/test_topology_interaction.py tests/ui/test_app_logic.py -q`
Expected: PASS

- [ ] **Step 2: 如测试通过，再跑一次全量测试**

Run: `pytest -q`
Expected: PASS

- [ ] **Step 3: 用最小命令检查 HTML 关键片段**

Run: `python3 - <<'PY'\nfrom epsloadpath.ui.topology import render_topology_html\nhtml = render_topology_html({})\nfor token in ['input_pinion_shaft', 'left_tie_rod', '助力小齿轮轴', '蜗杆蜗轮副']:\n    print(token, token in html)\nPY`
Expected: 全部为 `True`

- [ ] **Step 4: 记录未完成边界**

要求:
- 明确新增结构节点仍为纯示意节点
- 明确底层 Stage1 仍未真正双小齿轮化

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/topology.py src/epsloadpath/ui/topology_interaction.py tests/ui/test_topology.py tests/ui/test_topology_interaction.py tests/ui/test_app_logic.py
git commit -m "feat: add dual-pinion topology view"
```
