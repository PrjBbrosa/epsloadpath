# 工作台布局与交互二轮打磨 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 解决截图反馈的底部空间不足、拓扑不可拖动/不居中、局部文字拥挤、模块树不可折叠、左右栏拖拽不可感知问题。

**Architecture:** 保持 NiceGUI 服务端状态与现有 `WorkbenchState` 不变；新增/调整的都是 UI HTML/CSS/JS 层。`module_tree.py` 负责树结构，`topology.py` 负责工程图节点与排版规则，`workbench_layout.py` 负责客户端视图态和拖拽，`app.py` 只负责装配。

**Tech Stack:** Python 3.12, NiceGUI, pytest, Playwright smoke。测试以纯函数/HTML/CSS/JS 子串断言为第一层，以浏览器尺寸和 pointer drag 为最终验收。

---

## 文件结构

修改：
- `src/epsloadpath/ui/app.py`：页面纵向流、dock 高度、CSS、dock resize handle、拓扑工具条装配。
- `src/epsloadpath/ui/workbench_layout.py`：新增 topology pan/center、dock resize、强化 side gutter drag、module tree group persistence。
- `src/epsloadpath/ui/module_tree.py`：改为 collapsible group tree。
- `src/epsloadpath/ui/topology.py`：卡片排版规则与关键节点间距调整。
- `tests/ui/test_app_logic.py`：CSS/装配契约。
- `tests/ui/test_workbench_layout.py`：JS 契约。
- `tests/ui/test_module_tree.py`：树 group 契约。
- `tests/ui/test_topology.py`：拓扑布局规则。

新增：
- `docs/reports/2026-07-05-workbench-layout-polish.md`：实施完成后的验证报告。
- `tests/ui/test_workbench_browser_smoke.py`：仅在项目已有 Playwright 测试依赖且能稳定运行时新增；若没有该依赖，浏览器 smoke 结果写入验证报告。

---

## Task 1: 页面纵向流和可调高 dock

**Files:**
- Modify: `src/epsloadpath/ui/app.py`
- Modify: `src/epsloadpath/ui/workbench_layout.py`
- Test: `tests/ui/test_app_logic.py`
- Test: `tests/ui/test_workbench_layout.py`

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_app_logic.py` 追加：

```python
def test_app_shell_allows_document_scroll_for_large_dock():
    assert "height: 100vh;" not in APP_CSS.split(".stage1-shell", 1)[1].split("}", 1)[0]
    assert "min-height: 100vh" in APP_CSS.split(".stage1-shell", 1)[1].split("}", 1)[0]
    assert "overflow: visible" in APP_CSS.split(".stage1-shell", 1)[1].split("}", 1)[0]


def test_dock_uses_resizable_height_variable_and_large_canvas_frame():
    assert "--dock-height" in APP_CSS
    assert "height: var(--dock-height" in APP_CSS
    assert ".dock-resize-handle" in APP_CSS
    assert ".sweep-canvas-frame" in APP_CSS
    assert "min-height: 360px" in APP_CSS
```

在 `tests/ui/test_workbench_layout.py` 追加：

```python
def test_layout_js_supports_dock_vertical_resize():
    js = get_workbench_layout_js()
    assert "dock-resize-handle" in js
    assert "--dock-height" in js
    assert "eps.wb.dockHeight" in js
    assert "720" in js
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest \
  tests/ui/test_app_logic.py::test_app_shell_allows_document_scroll_for_large_dock \
  tests/ui/test_app_logic.py::test_dock_uses_resizable_height_variable_and_large_canvas_frame \
  tests/ui/test_workbench_layout.py::test_layout_js_supports_dock_vertical_resize -v
```

Expected: FAIL，因为 CSS/JS 尚未包含这些契约。

- [ ] **Step 3: 修改 CSS**

在 `APP_CSS` 中将 `.stage1-shell` 改为：

```css
.stage1-shell {
  width: 100%;
  margin: 0;
  padding: 14px 20px 24px;
  min-height: 100vh;
  height: auto;
  overflow: visible;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
```

将 `.workbench-cols` 增加稳定高度：

```css
.workbench-cols {
  display: flex;
  align-items: stretch;
  flex: none;
  min-height: clamp(620px, 72vh, 900px);
  gap: 0;
}
```

将 `.workbench-dock` 改为：

```css
.workbench-dock {
  --dock-height: 420px;
  flex: none;
  height: var(--dock-height, 420px);
  min-height: 180px;
  max-height: none;
  border: 1px solid #d0ccc6;
  background: #fff;
  display: flex;
  flex-direction: column;
}
.dock-resize-handle {
  height: 10px;
  cursor: row-resize;
  background: #e7e4df;
  border-top: 1px solid #d0ccc6;
  border-bottom: 1px solid #d0ccc6;
  touch-action: none;
}
.dock-resize-handle:hover,
.dock-resize-handle.active {
  background: rgba(204, 0, 0, 0.18);
}
.sweep-canvas-frame {
  min-height: 360px;
  border: 1px solid #d0ccc6;
  background: #fff;
  overflow: auto;
}
```

- [ ] **Step 4: 装配 dock resize handle 和 sweep frame**

在 `_render_dock` 的 `with ui.element("div").classes("workbench-dock"):` 开头插入：

```python
ui.html('<div class="dock-resize-handle" aria-label="调整底部区域高度"></div>')
```

在 Sweep panel 内将当前 `chart_box` 外侧包一层：

```python
with ui.element("div").classes("sweep-canvas-frame"):
    chart_box = ui.html('<div class="dock-status">选择参数后执行扫描。</div>').classes("sweep-chart")
```

- [ ] **Step 5: 增加 dock resize JS**

在 `get_workbench_layout_js()` 中加入：

```javascript
function setDockHeight(px) {
  var dock = document.querySelector('.workbench-dock');
  if (!dock) return;
  var next = clamp(px, 180, 720);
  dock.style.setProperty('--dock-height', next + 'px');
  storage.setItem('eps.wb.dockHeight', String(next));
}

function bindDockResize() {
  var handle = document.querySelector('.dock-resize-handle');
  var dock = document.querySelector('.workbench-dock');
  if (!handle || !dock || handle._dockResizeBound) return;
  handle._dockResizeBound = true;
  var saved = numberFromStorage('eps.wb.dockHeight', 420);
  setDockHeight(saved);
  handle.addEventListener('pointerdown', function(event) {
    event.preventDefault();
    handle.classList.add('active');
    handle.setPointerCapture(event.pointerId);
    var startY = event.clientY;
    var startH = dock.getBoundingClientRect().height;
    function move(moveEvent) {
      setDockHeight(startH + moveEvent.clientY - startY);
    }
    function up(upEvent) {
      handle.classList.remove('active');
      handle.releasePointerCapture(upEvent.pointerId);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
    }
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
  });
}
```

在初始化序列调用 `bindDockResize();`。

- [ ] **Step 6: 验证**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_logic.py tests/ui/test_workbench_layout.py -v
```

Expected: PASS。

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/app.py src/epsloadpath/ui/workbench_layout.py tests/ui/test_app_logic.py tests/ui/test_workbench_layout.py
git commit -m "feat: allow vertical workbench scroll and resizable dock"
```

---

## Task 2: 拓扑 drag-to-pan 和默认居中

**Files:**
- Modify: `src/epsloadpath/ui/workbench_layout.py`
- Modify: `src/epsloadpath/ui/app.py`
- Test: `tests/ui/test_workbench_layout.py`
- Test: `tests/ui/test_app_logic.py`

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_workbench_layout.py` 追加：

```python
def test_layout_js_supports_topology_drag_pan_and_centering():
    js = get_workbench_layout_js()
    assert "centerTopologyView" in js
    assert "bindTopologyPan" in js
    assert "scrollLeft" in js
    assert "scrollTop" in js
    assert "topo-center" in js
    assert "[data-block]" in js
```

在 `tests/ui/test_app_logic.py` 追加：

```python
def test_topology_toolbar_exposes_center_control():
    from epsloadpath.ui.workbench_layout import build_zoom_toolbar_html

    html = build_zoom_toolbar_html()

    assert 'id="topo-center"' in html
    assert "居中" in html
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest \
  tests/ui/test_workbench_layout.py::test_layout_js_supports_topology_drag_pan_and_centering \
  tests/ui/test_app_logic.py::test_topology_toolbar_exposes_center_control -v
```

Expected: FAIL。

- [ ] **Step 3: 修改 toolbar**

在 `build_zoom_toolbar_html()` 中新增：

```html
<button id="topo-center" class="topology-tool-btn" type="button" title="居中">居中</button>
```

- [ ] **Step 4: 增加居中与平移 JS**

在 `get_workbench_layout_js()` 中加入：

```javascript
function centerTopologyView(force) {
  if (!scrollArea) return;
  if (!force && storage.getItem('eps.wb.topologyUserPanned') === '1') return;
  var left = Math.max(0, (scrollArea.scrollWidth - scrollArea.clientWidth) / 2);
  var top = Math.max(0, (scrollArea.scrollHeight - scrollArea.clientHeight) / 2 - 24);
  scrollArea.scrollLeft = left;
  scrollArea.scrollTop = top;
}

function shouldSkipPan(target) {
  return Boolean(target.closest('[data-block], button, input, select, textarea, a'));
}

function bindTopologyPan() {
  if (!scrollArea || scrollArea._topologyPanBound) return;
  scrollArea._topologyPanBound = true;
  scrollArea.addEventListener('pointerdown', function(event) {
    if (shouldSkipPan(event.target)) return;
    event.preventDefault();
    storage.setItem('eps.wb.topologyUserPanned', '1');
    scrollArea.classList.add('is-panning');
    scrollArea.setPointerCapture(event.pointerId);
    var startX = event.clientX;
    var startY = event.clientY;
    var startLeft = scrollArea.scrollLeft;
    var startTop = scrollArea.scrollTop;
    function move(moveEvent) {
      scrollArea.scrollLeft = startLeft - (moveEvent.clientX - startX);
      scrollArea.scrollTop = startTop - (moveEvent.clientY - startY);
    }
    function up(upEvent) {
      scrollArea.classList.remove('is-panning');
      scrollArea.releasePointerCapture(upEvent.pointerId);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
    }
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
  });
}
```

在 zoom reset 和 center 按钮中调用：

```javascript
if (zoomReset) zoomReset.addEventListener('click', function() {
  setUserScale(1);
  storage.removeItem('eps.wb.topologyUserPanned');
  centerTopologyView(true);
});
var center = document.getElementById('topo-center');
if (center) center.addEventListener('click', function() {
  storage.removeItem('eps.wb.topologyUserPanned');
  centerTopologyView(true);
});
```

在 `updateTopologyScaleFrame()` 末尾调用 `centerTopologyView(false);`，并在初始化序列调用 `bindTopologyPan();`。

- [ ] **Step 5: 增加 CSS 反馈**

在 `APP_CSS` 中追加：

```css
.topology-scroll-area {
  cursor: grab;
}
.topology-scroll-area.is-panning {
  cursor: grabbing;
  user-select: none;
}
.topology-scroll-area [data-block],
.topology-scroll-area button {
  cursor: pointer;
}
```

- [ ] **Step 6: 验证**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_workbench_layout.py tests/ui/test_app_logic.py -v
```

Expected: PASS。

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/app.py src/epsloadpath/ui/workbench_layout.py tests/ui/test_app_logic.py tests/ui/test_workbench_layout.py
git commit -m "feat: add topology pan and center controls"
```

---

## Task 3: 左侧模块树改为可折叠路径 group

**Files:**
- Modify: `src/epsloadpath/ui/module_tree.py`
- Modify: `src/epsloadpath/ui/app.py`
- Modify: `src/epsloadpath/ui/workbench_layout.py`
- Test: `tests/ui/test_module_tree.py`
- Test: `tests/ui/test_workbench_layout.py`

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_module_tree.py` 追加：

```python
def test_module_tree_wraps_blocks_in_collapsible_groups():
    html = build_module_tree_html(
        selected_block_id="worm_shaft",
        block_values={"worm_shaft": {"fa_N": 2985.6}, "rack": {"f_net_N": 5554.2}},
    )

    assert 'class="module-tree-root"' in html
    assert 'data-tree-group="input"' in html
    assert 'data-tree-group="assist"' in html
    assert 'data-tree-group="output"' in html
    assert 'data-tree-group-toggle="assist"' in html
    assert 'data-tree-group-body="assist"' in html
    assert "ACTIVE" in html
    assert "SOLVED" in html
```

在 `tests/ui/test_workbench_layout.py` 追加：

```python
def test_layout_js_persists_module_tree_group_open_state():
    js = get_workbench_layout_js()
    assert "data-tree-group-toggle" in js
    assert "eps.wb.treeGroups" in js
    assert "module-tree-group collapsed" in js
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest \
  tests/ui/test_module_tree.py::test_module_tree_wraps_blocks_in_collapsible_groups \
  tests/ui/test_workbench_layout.py::test_layout_js_persists_module_tree_group_open_state -v
```

Expected: FAIL。

- [ ] **Step 3: 改造 module_tree.py 数据结构**

将 `_TREE_SECTIONS` 改为带 key 的元组：

```python
_TREE_SECTIONS = (
    ("input", "输入路径", ("driver_input", "input_pinion_mesh", "input_pinion_shaft", "input_brg_upper", "input_brg_lower")),
    ("assist", "助力路径", ("motor", "worm_mesh", "worm_shaft", "brg_worm_L", "brg_worm_R", "wheel_shaft", "brg_wheel_L", "brg_wheel_R")),
    ("output", "输出路径", ("assist_pinion_mesh", "rack")),
)
```

如果 `module_tree.py` 仍然只导入了 `Mapping`，同时补 `Sequence`：

```python
from typing import Mapping, Sequence
```

新增 helper：

```python
def _group_for_block(block_id: str | None) -> str:
    for key, _title, block_ids in _TREE_SECTIONS:
        if block_id in block_ids:
            return key
    return "input"


def _group_status(key: str, active_key: str, block_ids: Sequence[str], block_values: Mapping[str, Mapping[str, float]]) -> str:
    if key == active_key:
        return "ACTIVE"
    if any(block_values.get(block_id) for block_id in block_ids):
        return "SOLVED"
    return "IDLE"
```

`build_module_tree_html()` 输出 group：

```python
active_group = _group_for_block(selected_block_id)
parts.append('<div class="module-tree-root">')
for key, title, block_ids in _TREE_SECTIONS:
    status = _group_status(key, active_group, block_ids, block_values)
    collapsed = "" if key == active_group else " collapsed"
    parts.append(f'<div class="module-tree-group{collapsed}" data-tree-group="{key}">')
    parts.append(
        f'<button class="module-tree-group-head" data-tree-group-toggle="{key}" type="button">'
        f'<span class="module-tree-group-title">{escape(title)}</span>'
        f'<span class="module-tree-group-status">{status}</span>'
        f"{_render_group_metric(block_ids, block_values)}"
        "</button>"
    )
    parts.append(f'<div class="module-tree-group-body" data-tree-group-body="{key}">')
    for block_id in block_ids:
        parts.append(_render_tree_item(block_id, selected_block_id, block_values.get(block_id, {})))
    parts.append("</div></div>")
parts.append("</div>")
```

新增 `_render_group_metric()`，取 group 内第一个有 metric 的 block 复用 `_render_headline_metric()`。

- [ ] **Step 4: 更新 CSS**

在 `APP_CSS` 中新增：

```css
.module-tree-root {
  display: grid;
  gap: 8px;
}
.module-tree-group {
  border: 1px solid #d0ccc6;
  background: #fff;
}
.module-tree-group-head {
  width: 100%;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  gap: 8px;
  align-items: center;
  padding: 8px;
  border: 0;
  background: #f2f0ed;
  cursor: pointer;
  text-align: left;
}
.module-tree-group-status {
  font-size: 9px;
  letter-spacing: 1px;
  color: #888;
}
.module-tree-group:not(.collapsed) .module-tree-group-status {
  color: #cc0000;
}
.module-tree-group-body {
  display: grid;
  gap: 4px;
  padding: 6px;
}
.module-tree-group.collapsed .module-tree-group-body {
  display: none;
}
```

- [ ] **Step 5: 增加 group persistence JS**

在 `get_workbench_layout_js()` 中加入：

```javascript
function readTreeGroups() {
  try { return JSON.parse(storage.getItem('eps.wb.treeGroups') || '{}'); }
  catch (_) { return {}; }
}

function writeTreeGroups(groups) {
  storage.setItem('eps.wb.treeGroups', JSON.stringify(groups));
}

function bindModuleTreeGroups() {
  var groups = readTreeGroups();
  document.querySelectorAll('[data-tree-group]').forEach(function(group) {
    var key = group.getAttribute('data-tree-group');
    if (Object.prototype.hasOwnProperty.call(groups, key)) {
      group.classList.toggle('collapsed', groups[key] === false);
    }
  });
  document.querySelectorAll('[data-tree-group-toggle]').forEach(function(button) {
    if (button._treeGroupBound) return;
    button._treeGroupBound = true;
    button.addEventListener('click', function(event) {
      event.stopPropagation();
      var key = button.getAttribute('data-tree-group-toggle');
      var group = document.querySelector('[data-tree-group="' + key + '"]');
      if (!group) return;
      group.classList.toggle('collapsed');
      var next = readTreeGroups();
      next[key] = !group.classList.contains('collapsed');
      writeTreeGroups(next);
    });
  });
}
```

在初始化序列调用 `bindModuleTreeGroups();`。

- [ ] **Step 6: 验证**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_module_tree.py tests/ui/test_workbench_layout.py -v
```

Expected: PASS。

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/module_tree.py src/epsloadpath/ui/app.py src/epsloadpath/ui/workbench_layout.py tests/ui/test_module_tree.py tests/ui/test_workbench_layout.py
git commit -m "feat: add collapsible module tree groups"
```

---

## Task 4: 拓扑卡片排版规则与关键节点间距

**Files:**
- Modify: `src/epsloadpath/ui/topology.py`
- Test: `tests/ui/test_topology.py`

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_topology.py` 追加：

```python
def test_topology_cards_use_separate_text_and_metric_bands():
    html = render_topology_html(
        {
            "input_pinion_shaft": {"fu_N": 180.0},
            "worm_shaft": {"fa_N": 2985.6},
            "rack": {"f_net_N": 5554.2},
        }
    )

    assert "topo-card-title-band" in html
    assert "topo-card-subtitle-band" in html
    assert "topo-metric-band" in html
    assert "topo-vertical-metric-band" in html


def test_topology_layout_keeps_key_nodes_with_safe_gaps():
    from epsloadpath.ui.topology import get_topology_layout_rects

    rects = get_topology_layout_rects()

    assert rects["driver_input"].bottom <= rects["input_pinion_shaft"].top - 24
    assert rects["worm_shaft"].bottom <= rects["worm_mesh"].top - 18
    assert rects["rack"].top >= rects["assist_pinion_mesh"].bottom + 32
    assert rects["input_pinion_shaft"].width >= 78
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest \
  tests/ui/test_topology.py::test_topology_cards_use_separate_text_and_metric_bands \
  tests/ui/test_topology.py::test_topology_layout_keeps_key_nodes_with_safe_gaps -v
```

Expected: FAIL。

- [ ] **Step 3: 增加 rect 类型和导出函数**

在 `topology.py` 新增：

```python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TopologyRect:
    x: int
    y: int
    width: int
    height: int

    @property
    def top(self) -> int:
        return self.y

    @property
    def bottom(self) -> int:
        return self.y + self.height

    @property
    def right(self) -> int:
        return self.x + self.width
```

并新增：

```python
def get_topology_layout_rects() -> dict[str, TopologyRect]:
    return {
        "driver_input": TopologyRect(*_DRIVER_INPUT),
        "input_pinion_shaft": TopologyRect(*_INPUT_SHAFT),
        "worm_shaft": TopologyRect(*_WORM_SHAFT),
        "worm_mesh": TopologyRect(_WORM_MESH[0], _WORM_MESH[1], _WORM_MESH[2], 34),
        "assist_pinion_mesh": TopologyRect(_HELICAL_MESH[0], _HELICAL_MESH[1], _HELICAL_MESH[2], 34),
        "rack": TopologyRect(*_RACK),
    }
```

- [ ] **Step 4: 调整关键坐标**

将关键常量改为更疏朗的安全区：

```python
_INPUT_SHAFT = (88, 190, 82, 330)
_DRIVER_INPUT = (66, 92, 126, 64)
_INPUT_MESH = (230, 438, 128)
_WORM_SHAFT = (602, 156, 260, 86)
_WORM_MESH = (678, 278, 124)
_WHEEL_SHAFT = (690, 342, 82, 252)
_HELICAL_MESH = (538, 514, 132)
_RACK = (190, 624, 590, 96)
```

随后同步 `_render_connections()` 中与这些节点边缘对齐的线坐标。更新时只移动与上述节点相连的线，保持结构关系不变。

- [ ] **Step 5: 改造 `_render_card()` 内部 band**

把当前 `justify-content:center` 的单流结构改成独立 band：

```python
f'display:grid;grid-template-rows:1fr auto;align-items:stretch;overflow:hidden;">'
```

水平卡片输出：

```html
<div class="topo-card-title-band" style="display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;padding:8px 8px 4px;">
  <div class="topo-card-title-text">{label_cn}</div>
  <div class="topo-card-subtitle-band">{label_en}</div>
</div>
<div class="topo-metric-band" style="min-height:42px;display:flex;align-items:center;justify-content:center;padding:4px 8px 8px;">
  {metric_html}
</div>
```

竖向卡片输出：

```html
<div class="topo-card-title-band" style="display:flex;align-items:center;justify-content:center;padding:10px 8px 4px;">
  <div class="topo-card-title-text" style="writing-mode:vertical-rl;text-orientation:mixed;">{label_cn}</div>
</div>
<div class="topo-vertical-metric-band" style="min-height:48px;display:flex;align-items:center;justify-content:center;padding:4px 6px 8px;">
  {metric_html}
</div>
```

metric helper 继续使用 `_split_metric_unit()` 和 `_format_value()`，但 badge 外层固定 `min-height`，不挤压标题 band。

- [ ] **Step 6: 验证**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_topology.py -v
```

Expected: PASS。

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/topology.py tests/ui/test_topology.py
git commit -m "fix: space topology text and metric bands"
```

---

## Task 5: 左右分隔条可见化并锁定拖拽行为

**Files:**
- Modify: `src/epsloadpath/ui/app.py`
- Modify: `src/epsloadpath/ui/workbench_layout.py`
- Test: `tests/ui/test_app_logic.py`
- Test: `tests/ui/test_workbench_layout.py`

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_app_logic.py` 追加：

```python
def test_resize_handles_are_visible_and_have_grip_rules():
    assert "width: 12px" in APP_CSS
    assert ".wb-handle-grip" in APP_CSS
    assert "touch-action: none" in APP_CSS
    assert "user-select: none" in APP_CSS
```

在 `tests/ui/test_workbench_layout.py` 追加：

```python
def test_resize_js_uses_event_delegation_and_persisted_widths():
    js = get_workbench_layout_js()
    assert "bindResizeHandles" in js
    assert "closest('.wb-handle')" in js
    assert "eps.wb.colLeft" in js
    assert "eps.wb.colRight" in js
    assert "420" in js
    assert "520" in js
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest \
  tests/ui/test_app_logic.py::test_resize_handles_are_visible_and_have_grip_rules \
  tests/ui/test_workbench_layout.py::test_resize_js_uses_event_delegation_and_persisted_widths -v
```

Expected: FAIL。

- [ ] **Step 3: 更新 handle DOM**

在 `render_workbench()` 中将 handle HTML 改为：

```python
ui.html('<div class="wb-handle" data-resize="left"><span class="wb-handle-grip"></span></div>')
_render_topology_column(ui, state, linked_block_ids, topology_bridge_handler)
ui.html('<div class="wb-handle" data-resize="right"><span class="wb-handle-grip"></span></div>')
```

- [ ] **Step 4: 更新 CSS**

将 `.wb-handle` 改为：

```css
.wb-handle {
  width: 12px;
  flex: none;
  cursor: col-resize;
  background: #e7e4df;
  border-left: 1px solid #d0ccc6;
  border-right: 1px solid #d0ccc6;
  display: flex;
  align-items: center;
  justify-content: center;
  touch-action: none;
  user-select: none;
  z-index: 2;
}
.wb-handle-grip {
  width: 3px;
  height: 28px;
  border-left: 1px solid #aaa;
  border-right: 1px solid #aaa;
}
.wb-handle:hover,
.wb-handle.active {
  background: rgba(204, 0, 0, 0.18);
}
```

栏宽范围同步调整：

```css
.col-left { width: var(--col-left-w, 300px); }
.col-right { width: var(--col-right-w, 400px); }
```

- [ ] **Step 5: 更新 JS 为事件委托**

把 `bindResizeHandles()` 改为绑定 `.stage1-shell`：

```javascript
function bindResizeHandles() {
  var shell = document.querySelector('.stage1-shell');
  if (!shell || shell._wbResizeBound) return;
  shell._wbResizeBound = true;
  shell.addEventListener('pointerdown', function(event) {
    var handle = event.target.closest('.wb-handle');
    if (!handle || !cols) return;
    event.preventDefault();
    var target = handle.getAttribute('data-resize');
    handle.classList.add('active');
    handle.setPointerCapture(event.pointerId);
    function move(moveEvent) {
      var rect = cols.getBoundingClientRect();
      if (target === 'left') {
        var leftWidth = clamp(moveEvent.clientX - rect.left, 220, 420);
        document.documentElement.style.setProperty('--col-left-w', leftWidth + 'px');
        storage.setItem('eps.wb.colLeft', String(leftWidth));
      }
      if (target === 'right') {
        var rightWidth = clamp(rect.right - moveEvent.clientX, 320, 520);
        document.documentElement.style.setProperty('--col-right-w', rightWidth + 'px');
        storage.setItem('eps.wb.colRight', String(rightWidth));
      }
    }
    function up(upEvent) {
      handle.classList.remove('active');
      handle.releasePointerCapture(upEvent.pointerId);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
    }
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
  });
}
```

- [ ] **Step 6: 验证**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_logic.py tests/ui/test_workbench_layout.py -v
```

Expected: PASS。

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/app.py src/epsloadpath/ui/workbench_layout.py tests/ui/test_app_logic.py tests/ui/test_workbench_layout.py
git commit -m "fix: make workbench resize gutters visible and robust"
```

---

## Task 6: 浏览器级验收

**Files:**
- Create: `docs/reports/2026-07-05-workbench-layout-polish.md`
- Create: `tests/ui/test_workbench_browser_smoke.py`（仅当项目已有 Playwright 测试依赖；否则不创建测试文件）

- [ ] **Step 1: 运行 UI 单测**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m pytest tests/ui -q
```

Expected: PASS。

- [ ] **Step 2: 启动 NiceGUI**

Run:

```bash
PYTHONPATH=src .venv/bin/python -m epsloadpath.ui.app
```

Expected: 输出 `NiceGUI ready to go on http://127.0.0.1:8080` 或空闲端口。

- [ ] **Step 3: 浏览器 smoke 核对**

用 Playwright 或人工浏览器核对：

```text
1. 1440x900：拓扑首屏水平居中；页面可纵向滚动；dock 默认高度约 420px。
2. 1920x1080：中栏吸收宽度；点击“居中”后拓扑居中。
3. 拖动拓扑空白区：scrollLeft/scrollTop 变化，点击 block 仍选中。
4. 拖动左/右 gutter：对应栏宽变化超过 40px，刷新后宽度保持。
5. 左侧模块树：默认只展开一个路径；切换 group 后能展开/收起。
6. SWEEP：执行扫描后图表在不低于 360px 的 frame 中显示。
7. 红框关键节点：驾驶员输入、输入小齿轮轴、蜗杆轴、齿条没有文字/数值重叠。
```

- [ ] **Step 4: 写任务报告**

创建 `docs/reports/2026-07-05-workbench-layout-polish.md`：

```markdown
# Workbench Layout Polish

## Summary

完成二轮布局打磨：页面纵向滚动、dock 可调高、拓扑可拖动且居中、模块树 group 折叠、拓扑文字安全区和可见分隔条。

## Scope

- `src/epsloadpath/ui/app.py`
- `src/epsloadpath/ui/workbench_layout.py`
- `src/epsloadpath/ui/module_tree.py`
- `src/epsloadpath/ui/topology.py`
- `tests/ui/test_app_logic.py`
- `tests/ui/test_workbench_layout.py`
- `tests/ui/test_module_tree.py`
- `tests/ui/test_topology.py`

## Architecture Decisions

- 视口不再锁死为一个 100vh 工作台，底部分析区允许把页面撑长。
- 拓扑平移属于纯客户端视图态，不进入 `WorkbenchState`。
- 模块树 group 折叠状态存 localStorage，不触发计算。

## Verification

- `PYTHONPATH=src .venv/bin/python -m pytest tests/ui -q`: 写入本次运行的通过数量和耗时，例如 `250 passed in 1.39s`。
- Browser smoke: 写入本次核对的视口尺寸、拓扑拖拽/居中、Sweep、树折叠、gutter 拖拽和控制台错误数量。

## Remaining Work

- 若后续需要更复杂的拓扑自动布局，可把坐标常量进一步迁入 `topology_layout.py`。
```

- [ ] **Step 5: 最终检查**

Run:

```bash
git diff --check
git status --short
```

Expected: `git diff --check` 无输出；`git status` 只显示本轮相关文件和既有无关未跟踪文件。

- [ ] **Step 6: Commit**

```bash
git add docs/reports/2026-07-05-workbench-layout-polish.md
git commit -m "docs: record workbench layout polish verification"
```
