# 批次3A 画布与导航 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 画布探针(Pin 值贴块旁)、轴详图下钻+面包屑、快捷键与 Ctrl+K 命令面板。

**Architecture:** 全部构建在批次2 产出之上:探针用 scene 节点定位、随视口矩阵变换;下钻是 `view_mode` 状态分支;命令面板经 `__epsCenterOnNode` 居中。服务端状态变更一律走既有 bridge 事件模式。

**Tech Stack:** Python 3.12 + NiceGUI + pytest;无新依赖。

**Spec:** `docs/superpowers/specs/2026-07-11-stage3-workflow-enhancements-design.md` 第 2-4 节

## Global Constraints

- 注释/文档/commit 描述用中文;标识符保持英文。
- 不新增第三方依赖;不改 `modules/`、`assemblies/`、`core/`。
- 前置:批次2 已合并(提供 `get_dual_pinion_scene`、`anchor`、`window.__epsCenterOnNode`、视口 keydown 监听与输入框旁路模式)。
- 测试命令 `.venv/bin/python -m pytest`;每任务一次 commit。
- **开工前校准(每任务 Step 0,必做)**:本计划写于批次2 落地前,行号必然漂移;所有锚点用函数名/字符串。开工先 `grep -n` 确认锚点存在;锚点消失即 BLOCKED 上报,不猜。

---

### Task 1: 选中态 view_mode 与双击事件通道

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`(`TopologySelectionState` 扩展)
- Modify: `src/epsloadpath/ui/app.py`(`handle_topology_event` 分支)
- Modify: `src/epsloadpath/ui/topology.py`(`get_topology_bind_js` 加 dblclick)
- Test: `tests/ui/test_app_logic.py`、`tests/ui/test_topology.py`

**Interfaces:**
- Consumes: 现有 `TopologySelectionState(selected_block_id, linked_group)`、`handle_topology_event(state, *, block_id, click_type)`、`parse_topology_event_args`。
- Produces: `TopologySelectionState.view_mode: str = "topology"`、`.detail_block_id: str | None = None`;`SHAFT_DETAIL_BLOCKS = ("input_pinion_shaft", "worm_shaft", "wheel_shaft")`(topology_interaction.py);click_type 新值 `"dblclick"`、`"escape"`。Task 2/4 依赖。

- [ ] **Step 0: 校准** `grep -n "class TopologySelectionState" src/epsloadpath/ui/topology_interaction.py && grep -n "def handle_topology_event" src/epsloadpath/ui/app.py && grep -n "_topoBound" src/epsloadpath/ui/topology.py`

- [ ] **Step 1: 写失败测试**

`tests/ui/test_app_logic.py` 追加:

```python
def test_dblclick_on_shaft_enters_detail_and_escape_returns():
    """双击轴块进入下钻;Esc 先退下钻、再次 Esc 取消选中;非轴块双击不下钻。"""
    state = build_initial_state()

    state = app_module.handle_topology_event(state, block_id="worm_shaft", click_type="dblclick")
    assert state.selection.view_mode == "shaft_detail"
    assert state.selection.detail_block_id == "worm_shaft"
    assert state.selection.selected_block_id == "worm_shaft"

    state = app_module.handle_topology_event(state, block_id="", click_type="escape")
    assert state.selection.view_mode == "topology"
    assert state.selection.selected_block_id == "worm_shaft"  # 选中保留

    state = app_module.handle_topology_event(state, block_id="", click_type="escape")
    assert state.selection.selected_block_id is None

    state = app_module.handle_topology_event(state, block_id="rack", click_type="dblclick")
    assert state.selection.view_mode == "topology"  # 非轴块不下钻
```

`tests/ui/test_topology.py` 追加:

```python
def test_topology_bind_js_emits_dblclick_events():
    from epsloadpath.ui.topology import get_topology_bind_js

    js = get_topology_bind_js(bridge_element_id=42)
    assert "dblclick" in js
    assert "clickType: 'dblclick'" in js
```

- [ ] **Step 2: 运行确认失败**

- [ ] **Step 3: 实现**

3a. `TopologySelectionState` 追加字段(均带默认,放最后):`view_mode: str = "topology"`、`detail_block_id: str | None = None`;同文件加常量 `SHAFT_DETAIL_BLOCKS: tuple[str, ...] = ("input_pinion_shaft", "worm_shaft", "wheel_shaft")`。

3b. `handle_topology_event`(app.py)在 `reduce_selection` 调用前插入分支:

```python
    if click_type == "dblclick":
        if block_id in SHAFT_DETAIL_BLOCKS:
            return replace(
                state,
                selection=replace(
                    state.selection,
                    selected_block_id=block_id,
                    detail_block_id=block_id,
                    view_mode="shaft_detail",
                    linked_group=None,
                ),
            )
        return state
    if click_type == "escape":
        if state.selection.view_mode == "shaft_detail":
            return replace(
                state,
                selection=replace(state.selection, view_mode="topology", detail_block_id=None),
            )
        return replace(
            state,
            selection=replace(state.selection, selected_block_id=None, linked_group=None),
        )
```

(import 补 `SHAFT_DETAIL_BLOCKS`。)

3c. `get_topology_bind_js` 的 blocks 绑定循环内(click 监听之后)追加:

```js
    el.addEventListener('dblclick', function(e) {
      e.stopPropagation();
      emitBlockEvent({blockId: el.getAttribute('data-block'), clickType: 'dblclick'});
    });
```

- [ ] **Step 4: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/app.py src/epsloadpath/ui/topology.py tests/ui/test_app_logic.py tests/ui/test_topology.py
git commit -m "feat: 选中态 view_mode 与轴块双击/Esc 事件通道"
```

---

### Task 2: 下钻视图与面包屑

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`_render_topology_column` 按 view_mode 分支;移除「选中即内联 shaftbox」;APP_CSS 加面包屑样式)
- Test: `tests/ui/test_app_logic.py`

**Interfaces:**
- Consumes: Task 1 的 view_mode;既有 `build_shaft_layout(block_id, state.input_data, state.extras)`、`render_shaft_svg(layout)`、`BLOCK_TITLES`。
- Produces: `_render_shaft_detail_view(ui, state, on_back)`;`on_view_back()` 回调(等价派发 escape)。

- [ ] **Step 0: 校准** `grep -n "shaftbox\|build_shaft_layout" src/epsloadpath/ui/app.py`(确认内联 shaftbox 渲染位置与调用签名)

- [ ] **Step 1: 写失败测试**

```python
def test_topology_column_branches_on_view_mode_and_inline_shaftbox_removed():
    """下钻分支渲染详图+面包屑;拓扑视图不再内联 shaftbox。"""
    source = inspect.getsource(app_module._render_topology_column)
    assert "view_mode" in source
    assert "_render_shaft_detail_view" in source
    assert "shaftbox" not in source

    detail_source = inspect.getsource(app_module._render_shaft_detail_view)
    assert "面包屑" in detail_source or "breadcrumb" in detail_source
    assert "render_shaft_svg" in detail_source
    assert "拓扑" in detail_source
```

- [ ] **Step 2: 确认失败 → 实现**

2a. `_render_topology_column` 开头(缩放工具条渲染之前)插入分支:

```python
    if state.selection.view_mode == "shaft_detail" and state.selection.detail_block_id:
        _render_shaft_detail_view(ui, state, on_view_back)
        return
```

(`on_view_back` 由 `page()` 传入——`_render_topology_column` 与 `render_workbench` 签名各加一个 `on_view_back: Callable[[], None]` 形参,`page()` 内定义:

```python
        def on_view_back() -> None:
            state_holder["state"] = handle_topology_event(
                state_holder["state"], block_id="", click_type="escape"
            )
            render.refresh()
```

签名变更后同步更新 `render_workbench` 调用点与 smoke 断言。)

2b. 新增函数(与 `_render_topology_column` 相邻):

```python
def _render_shaft_detail_view(ui: Any, state: WorkbenchState, on_back: Callable[[], None]) -> None:
    """轴详图下钻视图:面包屑 + 全尺寸自由体/剪力弯矩图(breadcrumb 返回拓扑)。"""
    block_id = state.selection.detail_block_id
    title = BLOCK_TITLES.get(block_id, block_id)
    with ui.element("div").classes("workbench-column topology-container col-mid shaft-detail-view"):
        with ui.element("div").classes("shaft-detail-breadcrumb"):
            ui.button("拓扑", on_click=on_back).props("flat dense no-caps color=grey-8 size=sm")
            ui.html(f'<span class="breadcrumb-sep">›</span><span class="breadcrumb-cur">{escape(title)}</span>')
        layout = build_shaft_layout(block_id, state.input_data, state.extras)
        if layout is not None:
            ui.html(f'<div class="shaft-detail-svg">{render_shaft_svg(layout)}</div>')
        else:
            ui.html('<div class="dock-status">该轴暂无详图数据。</div>')
```

2c. 删除拓扑分支中原「`selected` 非空时渲染 shaftbox」代码块(`build_shaft_layout`/`shaftbox` 内联段);APP_CSS 追加:

```css
.shaft-detail-breadcrumb {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  border-bottom: 1px solid #d0ccc6;
}
.breadcrumb-sep { color: #aaaaaa; }
.breadcrumb-cur { font-weight: 700; }
.shaft-detail-svg { padding: 16px; overflow: auto; }
```

- [ ] **Step 3: 通过 + 全量回归(smoke/签名断言按新形参更新)+ commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_logic.py
git commit -m "feat: 轴详图下钻视图与面包屑返回"
```

---

### Task 3: 画布探针

**Files:**
- Modify: `src/epsloadpath/ui/topology.py`(新增 `build_probe_labels_html`)
- Modify: `src/epsloadpath/ui/app.py`(`_render_topology_column` 拓扑分支接入探针层)
- Test: `tests/ui/test_topology.py`

**Interfaces:**
- Consumes: `get_dual_pinion_scene()`;`WatchPanelState.items / current_values`(`WatchItem` 字段名以 `assemblies/sweep.py` 定义为准,Step 0 校准);`_format_value`。
- Produces: `build_probe_labels_html(watch_state) -> str`(无 watch 项返回 `""`)。

- [ ] **Step 0: 校准** `grep -nA8 "class WatchItem" src/epsloadpath/assemblies/sweep.py`(确认块字段名,下文以 `item.block` 指代,按实际调整)

- [ ] **Step 1: 写失败测试**

```python
def test_probe_labels_anchor_to_blocks_and_stack():
    """探针按 watch 项渲染在对应块旁,同块多项垂直堆叠;空 watch 不渲染。"""
    from epsloadpath.assemblies.sweep import WatchItem
    from epsloadpath.ui.topology import build_probe_labels_html
    from epsloadpath.ui.watch_panel import WatchPanelState

    ws = WatchPanelState()
    ws.add_item(WatchItem("worm_shaft", "left_reaction", "force_x_N", "brg_worm_L.Fx"))
    ws.add_item(WatchItem("worm_shaft", "right_reaction", "force_x_N", "brg_worm_R.Fx"))
    ws.current_values = {"brg_worm_L.Fx": 1003.87, "brg_worm_R.Fx": 2985.6}

    html = build_probe_labels_html(ws)
    assert html.count('data-probe="1"') == 2
    assert "1,003.87" in html and "2,985.6" in html
    assert "brg_worm_L.Fx" in html
    # 同块堆叠:两个探针 top 不同
    import re
    tops = re.findall(r"top:(\d+)px", html)
    assert len(set(tops)) == 2

    assert build_probe_labels_html(WatchPanelState()) == ""
```

- [ ] **Step 2: 确认失败 → 实现**(topology.py 新增)

```python
def build_probe_labels_html(watch_state: Any) -> str:
    """画布探针:Pin 过的观测值贴在对应块右上角外侧,同块垂直堆叠。

    位于 .topology-zoom-content 内以世界坐标绝对定位,随视口矩阵变换。
    管理(增删)仍在 dock Watch 面板;探针只读。
    """
    if not watch_state.items:
        return ""
    nodes = {n.block_id: n for n in get_dual_pinion_scene().nodes if n.block_id}
    per_block_count: dict[str, int] = {}
    parts: list[str] = []
    for item in sorted(watch_state.items, key=lambda i: i.label):
        node = nodes.get(item.block)
        if node is None:
            continue
        idx = per_block_count.get(item.block, 0)
        per_block_count[item.block] = idx + 1
        value = watch_state.current_values.get(item.label)
        text = _format_value(value) if value is not None and value == value else "--"
        x = int(node.x + node.width + 6)
        y = int(node.y + idx * 20)
        parts.append(
            f'<div data-probe="1" style="position:absolute;left:{x}px;top:{y}px;'
            f'background:#ffffff;border:1px solid {_BORDER};padding:1px 5px;'
            f'font-size:9px;white-space:nowrap;pointer-events:none;">'
            f'<span style="color:{_TEXT_SECONDARY};">{item.label}</span> '
            f'<span style="font-family:monospace;color:{_ACCENT};">{text}</span></div>'
        )
    return "".join(parts)
```

接入:app.py `_render_topology_column` 拓扑分支中 `ui.html(render_topology_html(...))` 之后追加:

```python
                    probes = build_probe_labels_html(state.watch_state)
                    if probes:
                        ui.html(probes)
```

(import 补 `build_probe_labels_html`;插入位置必须在 `.topology-zoom-content` 容器内。)

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/topology.py src/epsloadpath/ui/app.py tests/ui/test_topology.py
git commit -m "feat: 画布探针标签随块定位与堆叠"
```

---

### Task 4: 快捷键补全与 Ctrl+K 命令面板

**Files:**
- Modify: `src/epsloadpath/ui/workbench_layout.py`(新增 `get_command_palette_js(bridge_element_id)`;视口 keydown 内补 +/−/Esc)
- Modify: `src/epsloadpath/ui/topology_interaction.py`(新增 `build_palette_entries()`)
- Modify: `src/epsloadpath/ui/app.py`(面板 HTML 容器 + 桥接线;APP_CSS 样式)
- Test: `tests/ui/test_workbench_layout.py`、`tests/ui/test_topology_interaction.py`

**Interfaces:**
- Consumes: 批次2 `window.__epsCenterOnNode`、视口 keydown(F 键已有,同一监听器内扩展);`BLOCK_TITLES`;拓扑桥事件模式(`escape` 走 Task 1 通道)。
- Produces: `build_palette_entries() -> list[dict[str, str]]`(`{"block_id","label_cn","label_en"}`);`get_command_palette_js(bridge_element_id) -> str`(派发 `palette_select_event`,detail 含 blockId)。

- [ ] **Step 0: 校准** `grep -n "event.key === 'f'" src/epsloadpath/ui/workbench_layout.py && grep -n "BLOCK_TITLES" src/epsloadpath/ui/topology_interaction.py`

- [ ] **Step 1: 写失败测试**

`tests/ui/test_workbench_layout.py` 追加:

```python
def test_viewport_keydown_covers_zoom_and_escape():
    from epsloadpath.ui.workbench_layout import get_viewport_matrix_js

    js = get_viewport_matrix_js()
    assert "event.key === '+'" in js and "event.key === '-'" in js
    assert "clickType: 'escape'" in js


def test_command_palette_js_filters_and_dispatches():
    from epsloadpath.ui.workbench_layout import get_command_palette_js

    js = get_command_palette_js(bridge_element_id=9)
    assert "event.key === 'k'" in js and "(event.ctrlKey || event.metaKey)" in js
    assert "palette_select_event" in js
    assert "__epsCenterOnNode" in js
    assert "ArrowDown" in js and "ArrowUp" in js and "Enter" in js
```

`tests/ui/test_topology_interaction.py` 追加:

```python
def test_palette_entries_cover_all_titled_blocks():
    from epsloadpath.ui.topology_interaction import BLOCK_TITLES, build_palette_entries

    entries = build_palette_entries()
    assert {e["block_id"] for e in entries} == set(BLOCK_TITLES)
    assert all("label_cn" in e for e in entries)
```

- [ ] **Step 2: 确认失败 → 实现**

2a. `build_palette_entries`(topology_interaction.py):

```python
def build_palette_entries() -> list[dict[str, str]]:
    """命令面板候选:全部有标题的计算 block(中文名/英文 id 双字段匹配)。"""
    return [
        {"block_id": block_id, "label_cn": title, "label_en": block_id}
        for block_id, title in BLOCK_TITLES.items()
    ]
```

2b. 视口 keydown(F 键分支后)追加:

```js
      if (event.key === '+') centerZoom(1.25);
      if (event.key === '-') centerZoom(1 / 1.25);
      if (event.key === 'Escape') {
        var bridge = document.querySelector('[data-topo-bridge]');
        var target = bridge || area;
        target.dispatchEvent(new CustomEvent('block_event', {
          detail: {blockId: '', clickType: 'escape'}, bubbles: true }));
      }
```

(app.py 中拓扑桥 element 加 `data-topo-bridge` 属性以便定位——`bridge = ui.element("div").style("display:none")` 后补 `.props('data-topo-bridge="1"')`,以实际 NiceGUI 写法为准,Step 0 校准现有桥的创建代码。)

2c. `get_command_palette_js(bridge_element_id)`(workbench_layout.py 新增,完整实现):

```python
def get_command_palette_js(bridge_element_id: int) -> str:
    """Ctrl/⌘+K 命令面板:过滤块列表、键盘导航、选中后居中并派发选块事件。"""
    return f"""
(function() {{
  var palette = document.getElementById('command-palette');
  if (!palette) return;
  palette.dataset.bridgeId = '{bridge_element_id}';
  if (window.__epsPaletteBound) return;
  window.__epsPaletteBound = true;
  var input = palette.querySelector('input');
  var list = palette.querySelector('.palette-list');
  var active = 0;
  function items() {{ return Array.prototype.slice.call(list.querySelectorAll('.palette-item')); }}
  function visible() {{ return items().filter(function(el) {{ return el.style.display !== 'none'; }}); }}
  function highlight() {{
    var vis = visible();
    items().forEach(function(el) {{ el.classList.remove('active'); }});
    if (!vis.length) return;
    active = Math.max(0, Math.min(active, vis.length - 1));
    vis[active].classList.add('active');
  }}
  function open() {{ palette.style.display = 'flex'; input.value = ''; filter(); input.focus(); }}
  function close() {{ palette.style.display = 'none'; }}
  function filter() {{
    var q = input.value.toLowerCase();
    items().forEach(function(el) {{
      var hay = (el.dataset.cn + ' ' + el.dataset.en).toLowerCase();
      el.style.display = hay.indexOf(q) >= 0 ? '' : 'none';
    }});
    active = 0; highlight();
  }}
  function choose() {{
    var vis = visible();
    if (!vis.length) return;
    var blockId = vis[active].dataset.blockId;
    close();
    if (window.__epsCenterOnNode) window.__epsCenterOnNode(blockId);
    var bridge = getHtmlElement(Number(palette.dataset.bridgeId));
    if (bridge) bridge.dispatchEvent(new CustomEvent('palette_select_event', {{
      detail: {{blockId: blockId}}, bubbles: true }}));
  }}
  document.addEventListener('keydown', function(event) {{
    if ((event.ctrlKey || event.metaKey) && event.key === 'k') {{
      event.preventDefault(); open(); return;
    }}
    if (palette.style.display === 'none' || !palette.style.display) return;
    if (event.key === 'Escape') {{ close(); event.stopPropagation(); }}
    if (event.key === 'ArrowDown') {{ active += 1; highlight(); event.preventDefault(); }}
    if (event.key === 'ArrowUp') {{ active -= 1; highlight(); event.preventDefault(); }}
    if (event.key === 'Enter') {{ choose(); }}
  }});
  input.addEventListener('input', filter);
  list.addEventListener('click', function(event) {{
    var item = event.target.closest('.palette-item');
    if (!item) return;
    active = visible().indexOf(item); choose();
  }});
}})();
"""
```

2d. app.py:`render()` 内渲染面板容器(隐藏浮层,候选由 `build_palette_entries()` 生成 `<div class="palette-item" data-block-id data-cn data-en>`),桥 `palette_select_event` → `on_select_block(blockId)`;`ui.run_javascript(get_command_palette_js(bridge.id))`。APP_CSS 追加面板样式(居中定位/白底/1px 边框/直角,`.palette-item.active` 背景 `#faf3f0`)。

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/workbench_layout.py src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/app.py tests/ui/test_workbench_layout.py tests/ui/test_topology_interaction.py
git commit -m "feat: 快捷键补全与 Ctrl+K 命令面板"
```

---

### Task 5: 批次3A 整体回归与冒烟

**Files:**
- Create: `docs/reports/2026-07-11-stage3a-canvas-navigation.md`

- [ ] **Step 1: 全量回归** → 0 failed
- [ ] **Step 2: 浏览器冒烟**(`PYTHONPATH=src .venv/bin/python -m epsloadpath.ui.app`)
  1. Pin 两个值(如 BRG WORM L/R 的 Fx)→ 画布蜗杆轴旁出现两个堆叠探针;重算后数值更新;缩放平移时探针跟随;
  2. 双击蜗杆轴 → 详图 + 面包屑;点「拓扑」返回;再双击 → Esc 返回;非轴块(齿条)双击无反应;
  3. F/+/− 生效;输入框聚焦时按 F 不触发;Esc 依次退下钻→取消选中;
  4. Ctrl/⌘+K → 输入「蜗杆」筛出两项 → ↑↓ 选择 → Enter → 该块选中且居中;
  5. 探针为 0 时画布无探针层残留。
- [ ] **Step 3: 写验收报告(对照 spec 3A 验收标准)+ commit**

```bash
git add docs/reports/2026-07-11-stage3a-canvas-navigation.md
git commit -m "docs: 批次3A 画布与导航验收报告"
```

---

## 执行注意事项

1. 任务顺序:1→2 硬依赖(view_mode);3 独立;4 依赖批次2 的 keydown 监听与 `__epsCenterOnNode`;全部串行执行(共享 app.py)。
2. `render_workbench`/`_render_topology_column` 签名在 Task 2 变更(加 `on_view_back`),smoke/bind_js 断言按新签名更新,不回退实现。
3. WatchItem 字段名、拓扑桥创建代码、`_render_topology_column` 现体——每任务 Step 0 校准后再动手。
