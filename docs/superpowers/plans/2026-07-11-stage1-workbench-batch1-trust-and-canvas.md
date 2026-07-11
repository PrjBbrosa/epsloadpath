# Stage1 工作台批次1（可信度与画布基础）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复 Stage1 工作台的结果可信度问题（脏状态 + 提交即重算），并补齐画布基础语义（真实适配缩放、载荷方向箭头、图例、警告徽章、可交互区分、格式统一）。

**Architecture:** 全部改动在现有 NiceGUI HTML 渲染管线内完成，不引入新依赖、不改计算内核。脏状态由「表单值 vs 最近成功求解快照」比较推导（单一真相源）；逐键反馈走纯 JS（避免全量 refresh 摧毁输入焦点），提交（blur/Enter）才触发服务端重算。

**Tech Stack:** Python 3.12 + NiceGUI + pytest。测试沿用本仓库惯例：纯函数直测 + 生成 HTML/JS 的子串断言 + `inspect.getsource` 接线断言。

**背景方案文档:** `docs/superpowers/specs/2026-07-11-stage1-workbench-ux-roadmap.md`

## Global Constraints

- 所有注释、文档、commit 描述使用中文；技术术语与代码标识符保持英文。
- 不新增第三方依赖；不修改 `src/epsloadpath/modules/`、`assemblies/`、`core/` 下的计算逻辑。
- 测试命令统一使用 `.venv/bin/python -m pytest`（pyproject 已配置 `pythonpath = ["src"]`）。
- 每个任务一次 commit，格式 `feat:|fix:|test: <中文描述>`。
- 画布固定尺寸常量维持 `_WIDTH = 960`、`_HEIGHT = 800` 不变（批次2 才动坐标模型）。
- 状态 chip 脏文案全仓库统一为字符串 `输入已修改 · 结果待更新`（JS 与 Python 两处必须一致）。

---

### Task 1: 脏状态模型与状态 chip

**Files:**
- Modify: `src/epsloadpath/ui/app.py:797-808`（WorkbenchState）
- Modify: `src/epsloadpath/ui/app.py:864-872` 附近（新增两个纯函数）
- Modify: `src/epsloadpath/ui/app.py:959-1008`（`_build_computed_state`、`_preserve_last_success_state`）
- Modify: `src/epsloadpath/ui/app.py:1617-1623`（`_render_hero`）
- Test: `tests/ui/test_app_logic.py`

**Interfaces:**
- Consumes: 现有 `WorkbenchState`、`build_initial_state()`、`recalculate_from_form_data(form_data, previous_state)`。
- Produces: `WorkbenchState.solved_form_snapshot: dict[str, Any] | None`；`is_state_dirty(state: WorkbenchState) -> bool`；`status_chip_text(state: WorkbenchState) -> str`。Task 2 依赖这两个函数名。

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_app_logic.py` 末尾追加（文件已 import `inspect`、`app_module`、`build_initial_state`、`recalculate_from_form_data`）：

```python
def test_is_state_dirty_tracks_form_edits_and_recalculation():
    """脏状态由表单值与最近成功求解快照的比较推导。"""
    state = build_initial_state()
    assert app_module.is_state_dirty(state) is False

    state.form_data["worm_mesh"]["torque_input_Nm"] = 12.5
    assert app_module.is_state_dirty(state) is True

    recalculated = recalculate_from_form_data(state.form_data, state)
    assert app_module.is_state_dirty(recalculated) is False


def test_status_chip_text_prioritizes_error_then_dirty_then_status():
    """chip 文案优先级：错误 > 脏状态 > 求解状态。"""
    state = build_initial_state()
    assert app_module.status_chip_text(state) == "示例参数"

    state.form_data["worm_mesh"]["torque_input_Nm"] = 12.5
    assert app_module.status_chip_text(state) == "输入已修改 · 结果待更新"

    state.form_data["worm_mesh"]["torque_input_Nm"] = None
    failed = recalculate_from_form_data(state.form_data, state)
    assert failed.error_message is not None
    assert app_module.status_chip_text(failed) == "校验失败"


def test_hero_uses_status_chip_text_and_primary_recalculate_button():
    """顶栏使用 chip 文案函数；重新计算为主按钮（红），恢复示例为次按钮。"""
    source = inspect.getsource(app_module._render_hero)
    assert "status_chip_text(state)" in source
    assert "color=red-8" in source
    assert "unelevated dense color=amber-8" not in source
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/ui/test_app_logic.py -q`
Expected: FAIL，`AttributeError: ... has no attribute 'is_state_dirty'`

- [ ] **Step 3: 实现**

3a. `WorkbenchState`（app.py:797）末尾追加字段（有默认值，放最后）：

```python
@dataclass(slots=True)
class WorkbenchState:
    """工作台状态。"""

    input_data: Stage1Input
    extras: DualPinionExtras
    dual_input_data: DualPinionInput
    form_data: dict[str, Any]
    dual_result: DualPinionResult | None
    error_message: str | None
    status_text: str
    selection: TopologySelectionState = field(default_factory=TopologySelectionState)
    watch_state: WatchPanelState = field(default_factory=WatchPanelState)
    solved_form_snapshot: dict[str, Any] | None = None
```

3b. 在 `reset_to_default_state` 之后新增两个纯函数：

```python
def is_state_dirty(state: WorkbenchState) -> bool:
    """当前表单值是否已偏离最近一次成功求解的输入快照。"""
    if state.solved_form_snapshot is None:
        return False
    return state.form_data != state.solved_form_snapshot


def status_chip_text(state: WorkbenchState) -> str:
    """状态 chip 文案：错误优先，其次脏状态，最后沿用求解状态。"""
    if state.error_message:
        return state.status_text
    if is_state_dirty(state):
        return "输入已修改 · 结果待更新"
    return state.status_text
```

3c. `_build_computed_state` 的 return 改为先构造 form_data 再带快照（app.py:975-988 替换）：

```python
    form_data = {
        **_serialize_input(input_data),
        "dual_extras": extras.model_dump(mode="json"),
    }
    return WorkbenchState(
        input_data=input_data,
        extras=extras,
        dual_input_data=dual_input_data,
        form_data=form_data,
        dual_result=dual_result,
        error_message=None,
        status_text=status_text,
        selection=selection,
        watch_state=watch_state,
        solved_form_snapshot=deepcopy(form_data),
    )
```

3d. `_preserve_last_success_state` 的 return 增加一行透传：

```python
        watch_state=_clone_watch_state(previous_state.watch_state),
        solved_form_snapshot=previous_state.solved_form_snapshot,
```

3e. `_render_hero` 整体替换（chip 用新函数 + 按钮主次对调；`escape` 已在文件头部 import）：

```python
def _render_hero(ui: Any, state: WorkbenchState, on_reset: Any, on_recalculate: Any) -> None:
    with ui.element("div").classes("hero-bar"):
        ui.html('<div class="hero-bar-title">EPS Stage1 工作台</div>')
        with ui.element("div").classes("hero-bar-status-row"):
            ui.html(f'<div class="status-chip">{escape(status_chip_text(state))}</div>')
            ui.button("恢复示例参数", on_click=on_reset).props("outline dense color=grey-8 size=sm")
            ui.button("重新计算", on_click=on_recalculate).props("unelevated dense color=red-8 size=sm")
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/ui/test_app_logic.py -q`
Expected: PASS（全部）

- [ ] **Step 5: 全量回归 + commit**

Run: `.venv/bin/python -m pytest tests/ -q`
Expected: PASS

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_logic.py
git commit -m "feat: 工作台脏状态模型与状态 chip 语义"
```

---

### Task 2: 提交即重算与结果过期即时反馈

**Files:**
- Modify: `src/epsloadpath/ui/workbench_layout.py`（新增 `get_form_commit_bind_js`；`get_workbench_layout_js` 开头清除 stale 类）
- Modify: `src/epsloadpath/ui/app.py`（APP_CSS 追加样式；page 新增 `on_form_commit`；`render_workbench`/`_render_input_column` 签名调整；删除左栏重复按钮）
- Test: `tests/ui/test_workbench_layout.py`、`tests/ui/test_app_logic.py`

**Interfaces:**
- Consumes: Task 1 的 `is_state_dirty`。
- Produces: `get_form_commit_bind_js(bridge_element_id: int) -> str`（workbench_layout.py）；`render_workbench` 新形参顺序 `(ui, state, detail_model, summary, linked_block_ids, on_recalculate, on_form_commit, on_select_group, on_select_block, topology_bridge_handler, on_pin, on_unpin)`（移除 on_reset）；`_render_input_column(ui, state, on_recalculate, on_form_commit, on_select_group, on_select_block)`。

- [ ] **Step 1: 写失败测试**

`tests/ui/test_workbench_layout.py`：在文件顶部 import 中加入 `get_form_commit_bind_js`，末尾追加：

```python
def test_form_commit_bridge_js_binds_commit_and_stale_feedback():
    """左栏输入：逐键置灰即时反馈，blur/Enter 派发提交事件。"""
    js = get_form_commit_bind_js(bridge_element_id=7)

    assert "commitBridgeId = '7'" in js
    assert "dispatchEvent(new CustomEvent('form_commit_event'" in js
    assert "focusout" in js
    assert "event.key !== 'Enter'" in js
    assert "results-stale" in js
    assert "输入已修改 · 结果待更新" in js
    assert "getHtmlElement(Number(bridgeId))" in js


def test_layout_js_clears_stale_flag_on_rerender():
    """每次重渲染后清除结果过期置灰。"""
    js = get_workbench_layout_js()
    assert "classList.remove('results-stale')" in js
```

`tests/ui/test_app_logic.py` 末尾追加：

```python
def test_input_column_has_commit_bridge_and_no_duplicate_buttons():
    """左栏接线提交桥、不再渲染重复的重算/恢复按钮。"""
    source = inspect.getsource(app_module._render_input_column)
    assert "form_commit_event" in source
    assert "get_form_commit_bind_js" in source
    assert "重新计算" not in source
    assert "恢复示例" not in source


def test_results_stale_styles_defined():
    """结果过期置灰样式已定义。"""
    assert "results-stale" in APP_CSS
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/ui/test_workbench_layout.py tests/ui/test_app_logic.py -q`
Expected: FAIL，`ImportError: cannot import name 'get_form_commit_bind_js'`

- [ ] **Step 3: 实现 workbench_layout.py**

3a. 在 `get_dock_unpin_bind_js` 之后新增：

```python
def get_form_commit_bind_js(bridge_element_id: int) -> str:
    """返回左栏输入提交（blur/Enter）与脏状态即时反馈的桥接脚本。

    逐键只做纯 JS 置灰（避免服务端 refresh 摧毁输入焦点），
    提交事件才回到服务端触发重算。
    """
    return f"""
(function() {{
  var panel = document.querySelector('.selected-input-panel');
  if (!panel) return;
  panel.dataset.commitBridgeId = '{bridge_element_id}';
  if (document.body.dataset.epsFormCommitBound === '1') return;
  document.body.dataset.epsFormCommitBound = '1';
  function inPanel(target) {{
    return Boolean(target && target.closest && target.closest('.selected-input-panel'));
  }}
  function emitCommit(target) {{
    var owner = target.closest('.selected-input-panel');
    var bridgeId = owner && owner.dataset.commitBridgeId;
    var bridge = bridgeId ? getHtmlElement(Number(bridgeId)) : null;
    if (!bridge) {{ console.warn('form commit bridge not found'); return; }}
    bridge.dispatchEvent(new CustomEvent('form_commit_event', {{ detail: {{}}, bubbles: true }}));
  }}
  document.addEventListener('input', function(event) {{
    if (!inPanel(event.target)) return;
    document.body.classList.add('results-stale');
    document.querySelectorAll('.status-chip').forEach(function(el) {{
      el.textContent = '输入已修改 · 结果待更新';
    }});
  }});
  document.addEventListener('focusout', function(event) {{
    if (!inPanel(event.target)) return;
    emitCommit(event.target);
  }});
  document.addEventListener('keydown', function(event) {{
    if (event.key !== 'Enter' || !inPanel(event.target)) return;
    emitCommit(event.target);
  }});
}})();
"""
```

3b. `get_workbench_layout_js` 返回串的 IIFE 开头（`var storage = window.localStorage;` 之前）插入一行：

```js
  document.body.classList.remove('results-stale');
```

- [ ] **Step 4: 实现 app.py**

4a. APP_CSS 字符串末尾（结尾 `"""` 前）追加：

```css
body.results-stale .col-right,
body.results-stale .workbench-dock,
body.results-stale .topo-metric-band,
body.results-stale .module-tree-metric {
  opacity: 0.45;
  transition: opacity 0.2s ease;
}
```

4b. workbench_layout 的 import 块加入 `get_form_commit_bind_js`。

4c. `page()` 内、`on_recalculate` 定义之后新增：

```python
        def on_form_commit() -> None:
            # 仅在表单真正变脏时重算，避免 Tab 巡航触发无谓 refresh
            if is_state_dirty(state_holder["state"]):
                on_recalculate()
```

4d. `render()` 中 `render_workbench(...)` 调用改为（on_reset 移除、on_form_commit 加入）：

```python
                    render_workbench(
                        ui,
                        state,
                        detail_model,
                        summary,
                        linked_block_ids,
                        on_recalculate,
                        on_form_commit,
                        on_select_group,
                        on_select_block,
                        _handle_bridge_event,
                        on_pin,
                        on_unpin,
                    )
```

4e. `render_workbench` 签名与首行调用同步修改：

```python
def render_workbench(
    ui: Any,
    state: WorkbenchState,
    detail_model: DetailModel | None,
    summary: list[SummaryEntry],
    linked_block_ids: tuple[str, ...],
    on_recalculate: Callable[[], None],
    on_form_commit: Callable[[], None],
    on_select_group: Callable[[str], None],
    on_select_block: Callable[[str], None],
    topology_bridge_handler: Callable[[Any], None],
    on_pin: Callable[[WatchItem], None],
    on_unpin: Callable[[str], None],
) -> None:
    """渲染全宽三栏工作台与底部 dock。"""
    with ui.element("div").classes("workbench-cols"):
        _render_input_column(ui, state, on_recalculate, on_form_commit, on_select_group, on_select_block)
```

（函数其余部分不变。）

4f. `_render_input_column` 整体替换（去按钮、加提交桥）：

```python
def _render_input_column(
    ui: Any,
    state: WorkbenchState,
    on_recalculate: Callable[[], None],
    on_form_commit: Callable[[], None],
    on_select_group: Callable[[str], None],
    on_select_block: Callable[[str], None],
) -> None:
    """渲染左栏模块树与选中块输入；输入提交（blur/Enter）自动重算。"""
    with ui.element("div").classes("workbench-column form-card col-left"):
        values = build_dual_topology_block_values(state.dual_result) if state.dual_result is not None else {}
        ui.html(build_module_tree_html(selected_block_id=state.selection.selected_block_id, block_values=values))
        bridge = ui.element("div").style("display:none")
        bridge.on("tree_select_event", lambda e: on_select_block(_parse_tree_event_block_id(e.args)), ["detail"])
        ui.run_javascript(get_module_tree_bind_js(bridge.id))
        with ui.element("div").classes("selected-input-panel"):
            _render_selected_input_group(ui, state, on_recalculate, on_select_group)
        commit_bridge = ui.element("div").style("display:none")
        commit_bridge.on("form_commit_event", lambda _event: on_form_commit(), ["detail"])
        ui.run_javascript(get_form_commit_bind_js(commit_bridge.id))
```

- [ ] **Step 5: 运行确认通过 + 全量回归**

Run: `.venv/bin/python -m pytest tests/ui/test_workbench_layout.py tests/ui/test_app_logic.py -q` → PASS
Run: `.venv/bin/python -m pytest tests/ -q`
Expected: PASS。若 `tests/ui/test_app_smoke.py` 因 `render_workbench` 签名断言失败，按新签名更新该断言（形参名列表）。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py src/epsloadpath/ui/workbench_layout.py tests/ui/test_workbench_layout.py tests/ui/test_app_logic.py
git commit -m "feat: 输入提交自动重算与结果过期即时反馈"
```

---

### Task 3: 真实适配缩放、缩放工具条语义、平移标记会话化

**Files:**
- Modify: `src/epsloadpath/ui/topology.py:383-430`（`get_topology_bind_js` 中 `fitTopology`）
- Modify: `src/epsloadpath/ui/workbench_layout.py:6-17`（工具条）、`133-189`（pan 标记）、`307-323`（bindZoom）
- Test: `tests/ui/test_topology.py:168-181`（替换旧 fit 测试）、`tests/ui/test_workbench_layout.py`

**Interfaces:**
- Consumes: CSS 变量链 `--topology-scale = fit × user`（APP_CSS 已定义，不动）。
- Produces: 无新 Python 接口；JS 行为变更。

- [ ] **Step 1: 改写测试**

`tests/ui/test_topology.py`：将 `test_topology_bind_js_separates_fit_scale_from_user_scale`（约 168-181 行）整体替换为：

```python
def test_topology_bind_js_computes_real_fit_scale():
    """绑定脚本按滚动区可视尺寸计算真实适配缩放，且不覆盖用户缩放。"""
    from epsloadpath.ui.topology import get_topology_bind_js

    js = get_topology_bind_js(bridge_element_id=42)

    assert "--topology-fit-scale" in js
    assert "--topology-user-scale" not in js
    assert "--topology-scale" not in js
    assert "clientWidth" in js
    assert "Math.min(availW / 960, availH / 800)" in js
    assert "var scale = 1;" not in js
    assert "minHeight" not in js
    assert "resize" in js
```

`tests/ui/test_workbench_layout.py` 末尾追加：

```python
def test_zoom_toolbar_reset_button_labeled_as_action():
    """reset 按钮标签是动作而非目标值，避免与当前缩放值标签混淆。"""
    html = build_zoom_toolbar_html()
    assert ">重置<" in html
    assert 'title="重置缩放并居中"' in html


def test_layout_js_keeps_pan_flag_in_session_storage_only():
    """用户平移标记只在会话内生效，不跨会话禁用自动居中。"""
    js = get_workbench_layout_js()
    assert js.count("sessionStorage") >= 5
    assert "storage.setItem('eps.wb.topologyUserPanned'" not in js
    assert "storage.getItem('eps.wb.topologyUserPanned'" not in js
    assert "storage.removeItem('eps.wb.topologyUserPanned'" not in js
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/ui/test_topology.py tests/ui/test_workbench_layout.py -q`
Expected: FAIL（新断言全挂）

- [ ] **Step 3: 实现**

3a. `topology.py` 中 `fitTopology` 函数（get_topology_bind_js 内）替换为：

```js
	  function fitTopology(target) {{
	    var canvas = target.querySelector('.topology-canvas');
	    var scrollArea = target.querySelector('.topology-scroll-area');
	    if (!canvas || !scrollArea) return;
	    var padding = 32;
	    var availW = scrollArea.clientWidth - padding;
	    var availH = scrollArea.clientHeight - padding;
	    if (availW <= 0 || availH <= 0) return;
	    var scale = Math.min(availW / {_WIDTH}, availH / {_HEIGHT});
	    scale = Math.max(0.35, Math.min(scale, 1.5));
	    target.style.setProperty('--topology-fit-scale', String(scale));
	    if (window.__epsUpdateTopologyScaleFrame) window.__epsUpdateTopologyScaleFrame();
	  }}
```

（保留原有缩进风格；删除原 `target.style.minHeight = ...` 行。）

3b. `workbench_layout.py` 工具条替换（仅 reset 按钮两处属性变化）：

```python
def build_zoom_toolbar_html() -> str:
    """构造拓扑缩放工具条。"""
    return (
        '<div class="topology-toolbar">'
        '<button id="topo-zoom-out" class="topology-tool-btn" type="button" title="缩小">-</button>'
        '<button id="topo-zoom-reset" class="topology-tool-btn" type="button" title="重置缩放并居中">重置</button>'
        '<button id="topo-zoom-in" class="topology-tool-btn" type="button" title="放大">+</button>'
        '<button id="topo-center" class="topology-tool-btn" type="button" title="居中">居中</button>'
        '<span id="topo-zoom-level" class="topology-zoom-level" '
        'title="100% = 适配视图，非 1:1 像素">100%</span>'
        "</div>"
    )
```

3c. `get_workbench_layout_js` 中 `eps.wb.topologyUserPanned` 的 5 处读写全部改走 `window.sessionStorage`：

- `centerTopologyView`：`if (!force && window.sessionStorage.getItem('eps.wb.topologyUserPanned') === '1') return;`
- `bindTopologyPan` 的 pointerdown：`window.sessionStorage.setItem('eps.wb.topologyUserPanned', '1');`
- `bindTopologyScrollIntent` 的 scroll：`window.sessionStorage.setItem('eps.wb.topologyUserPanned', '1');`
- `bindZoom` 的 zoomReset：`window.sessionStorage.removeItem('eps.wb.topologyUserPanned');`
- `bindZoom` 的 center：`window.sessionStorage.removeItem('eps.wb.topologyUserPanned');`

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `.venv/bin/python -m pytest tests/ui/test_topology.py tests/ui/test_workbench_layout.py -q` → PASS
Run: `.venv/bin/python -m pytest tests/ -q` → PASS

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/topology.py src/epsloadpath/ui/workbench_layout.py tests/ui/test_topology.py tests/ui/test_workbench_layout.py
git commit -m "fix: 拓扑真实适配缩放、缩放工具条语义与平移标记会话化"
```

---

### Task 4: 载荷路径方向箭头

**Files:**
- Modify: `src/epsloadpath/ui/topology.py:288-360`（`_render_connections` 整体重写）
- Test: `tests/ui/test_topology.py`

**Interfaces:**
- Consumes: `get_topology_layout_rects()`、布局常量（不变）。
- Produces: SVG marker `#load-arrow`；边语义约定「`load()` 红虚线箭头 = 载荷传递（终点为流出方向），`solid()` 灰实线 = 支承/装配约束」。Task 5 图例依赖此约定。

- [ ] **Step 1: 写失败测试**

`tests/ui/test_topology.py` 末尾追加：

```python
def test_topology_connections_show_load_direction_arrows():
    """载荷传递边全部带方向箭头：驾驶员→齿条、电机路径→齿条、齿条→拉杆。"""
    html = render_topology_html({})

    assert '<marker id="load-arrow"' in html
    assert html.count('marker-end="url(#load-arrow)"') == 9
    # 支承/装配实线不带箭头
    assert 'stroke="#d0ccc6" stroke-width="1.2" marker-end' not in html


def test_topology_load_edges_use_orthogonal_routing():
    """传力边沿部件中心线正交布线，不再出现斜向魔法落点。"""
    html = render_topology_html({})
    # 旧实现中输入啮合→齿条的斜线落点 x=340（起点 x=294），重写后应消失
    assert 'x1="294" y1="472" x2="340"' not in html
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/ui/test_topology.py -q`
Expected: FAIL，`marker id="load-arrow"` 不存在

- [ ] **Step 3: 实现**

`_render_connections` 整体替换：

```python
def _render_connections() -> str:
    """生成 SVG 连接线覆盖层，所有坐标严格对齐组件边缘。

    边语义约定（与画布图例一致）：
    - solid 灰实线   = 支承/装配约束，无方向；
    - load  红虚线箭头 = 载荷传递，箭头指向载荷流出方向。
    """
    lines: list[str] = []
    rects = get_topology_layout_rects()
    driver = rects["driver_input"]
    input_shaft = rects["input_pinion_shaft"]
    input_mesh = rects["input_rack_mesh"]
    worm_shaft = rects["worm_shaft"]
    worm_mesh = rects["worm_mesh"]
    wheel_shaft = rects["wheel_shaft"]
    assist_mesh = rects["assist_pinion_mesh"]
    rack = rects["rack"]

    def solid(x1: int, y1: int, x2: int, y2: int) -> str:
        return (
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="{_BORDER}" stroke-width="1.2"/>'
        )

    def load(x1: int, y1: int, x2: int, y2: int) -> str:
        """载荷传递边：终点 (x2, y2) 为载荷流出方向，带箭头。"""
        return (
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="{_ACCENT}" stroke-width="1.5" stroke-dasharray="5,4" '
            f'opacity="0.85" marker-end="url(#load-arrow)"/>'
        )

    # ── 左侧输入路径 ──
    input_center_x = input_shaft.x + input_shaft.width // 2
    # 驾驶员输入 → 输入小齿轮轴（载荷入口）
    lines.append(load(input_center_x, driver.bottom, input_center_x, input_shaft.top))
    # 轴承 → 输入轴（支承约束）
    lines.append(solid(76, 252, input_shaft.x, 252))
    lines.append(solid(76, 452, input_shaft.x, 452))
    # 输入轴 → 输入啮合
    input_mesh_center_y = input_mesh.y + input_mesh.height // 2
    lines.append(load(input_shaft.right, input_mesh_center_y, input_mesh.x, input_mesh_center_y))
    # 输入啮合 → 齿条（沿啮合中心线垂直下行）
    input_mesh_center_x = input_mesh.x + input_mesh.width // 2
    lines.append(load(input_mesh_center_x, input_mesh.bottom, input_mesh_center_x, rack.top))

    # ── 右侧助力路径（电机与蜗杆轴同轴水平排列） ──
    lines.append(solid(528, 201, 540, 201))            # motor → BRG L（同轴装配）
    lines.append(solid(588, 201, worm_shaft.x, 201))   # BRG L → shaft
    lines.append(solid(worm_shaft.right, 201, _BRG_WORM_R[0], 201))
    # 蜗杆轴 → 蜗杆蜗轮副 → 助力小齿轮轴：统一沿助力轴中心线垂直下行
    assist_axis_x = wheel_shaft.x + wheel_shaft.width // 2
    lines.append(load(assist_axis_x, worm_shaft.bottom, assist_axis_x, worm_mesh.top))
    lines.append(load(assist_axis_x, worm_mesh.bottom, assist_axis_x, wheel_shaft.top))
    lines.append(solid(wheel_shaft.right, 366, _BRG_WHEEL_L[0], 366))
    lines.append(solid(wheel_shaft.right, 526, _BRG_WHEEL_R[0], 526))
    # 助力小齿轮轴 → 助力啮合
    assist_mesh_center_y = assist_mesh.y + assist_mesh.height // 2
    lines.append(load(wheel_shaft.x, assist_mesh_center_y, assist_mesh.right, assist_mesh_center_y))
    # 助力啮合 → 齿条
    assist_mesh_center_x = assist_mesh.x + assist_mesh.width // 2
    lines.append(load(assist_mesh_center_x, assist_mesh.bottom, assist_mesh_center_x, rack.top))

    # ── 底部输出结构 ──
    rack_center_y = rack.y + rack.height // 2
    # 齿条 → 左右拉杆（载荷流出）
    lines.append(load(rack.x, rack_center_y, _TIE_ROD_L[0] + _TIE_ROD_L[2], rack_center_y))
    lines.append(load(rack.right, rack_center_y, _TIE_ROD_R[0], rack_center_y))
    # 齿条 → 预紧衬套（装配约束）
    lines.append(solid(344, rack.bottom, 344, _PRELOAD_L[1]))
    lines.append(solid(596, rack.bottom, 596, _PRELOAD_R[1]))

    marker = (
        '<defs><marker id="load-arrow" markerWidth="7" markerHeight="7" '
        'refX="6" refY="3.5" orient="auto" markerUnits="userSpaceOnUse">'
        f'<path d="M0,0 L7,3.5 L0,7 z" fill="{_ACCENT}"/></marker></defs>'
    )
    return (
        f'<svg style="position:absolute;left:0;top:0;width:{_WIDTH}px;height:{_HEIGHT}px;'
        f'pointer-events:none;" xmlns="http://www.w3.org/2000/svg">'
        + marker
        + "\n".join(lines)
        + "</svg>"
    )
```

（9 条 load 边：驾驶员→输入轴、输入轴→输入啮合、输入啮合→齿条、蜗杆轴→蜗轮副、蜗轮副→助力轴、助力轴→助力啮合、助力啮合→齿条、齿条→左拉杆、齿条→右拉杆。）

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `.venv/bin/python -m pytest tests/ui/test_topology.py -q` → PASS
Run: `.venv/bin/python -m pytest tests/ -q` → PASS

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/topology.py tests/ui/test_topology.py
git commit -m "feat: 拓扑载荷路径方向箭头与正交布线"
```

---

### Task 5: 画布图例

**Files:**
- Modify: `src/epsloadpath/ui/topology.py`（新增 `_render_legend`，接入 `render_topology_html`）
- Test: `tests/ui/test_topology.py`

**Interfaces:**
- Consumes: Task 4 的边语义约定与颜色常量 `_ACCENT`、`_BORDER`、`_BRG_FIX`、`_BRG_FLT`。
- Produces: `_render_legend() -> str`，输出带 `data-node="canvas_legend"` 的图例容器。

- [ ] **Step 1: 写失败测试**

`tests/ui/test_topology.py` 末尾追加：

```python
def test_topology_canvas_renders_legend():
    """画布右上角图例解释边语义、FIX/FLT 与警告徽章。"""
    html = render_topology_html({})

    assert 'data-node="canvas_legend"' in html
    assert "载荷传递" in html
    assert "支承/装配" in html
    assert "FIX 定位端" in html
    assert "FLT 浮动端" in html
    assert "校核警告" in html
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/ui/test_topology.py::test_topology_canvas_renders_legend -q`
Expected: FAIL

- [ ] **Step 3: 实现**

`topology.py` 在 `_render_zone_labels` 之后新增：

```python
def _render_legend() -> str:
    """生成画布右上角的连线/符号图例。

    位置约束：right:16/top:16，宽约 460px，避开蜗杆轴（y≥156）与 BRG·R（x870,y176）。
    """
    item = "display:flex;align-items:center;gap:5px;"
    label = f"font-size:9px;color:{_TEXT_SECONDARY};letter-spacing:0.5px;white-space:nowrap;"
    return (
        '<div data-node="canvas_legend" style="position:absolute;right:16px;top:16px;'
        f'display:flex;gap:14px;align-items:center;background:rgba(255,255,255,0.85);'
        f'border:1px solid {_BORDER};padding:5px 10px;">'
        f'<div style="{item}">'
        f'<svg width="26" height="8"><line x1="0" y1="4" x2="19" y2="4" stroke="{_ACCENT}" '
        'stroke-width="1.5" stroke-dasharray="5,4"/>'
        f'<path d="M19,0.5 L26,4 L19,7.5 z" fill="{_ACCENT}"/></svg>'
        f'<span style="{label}">载荷传递</span></div>'
        f'<div style="{item}">'
        f'<svg width="26" height="8"><line x1="0" y1="4" x2="26" y2="4" stroke="{_BORDER}" stroke-width="1.5"/></svg>'
        f'<span style="{label}">支承/装配</span></div>'
        f'<div style="{item}">'
        f'<span style="width:10px;height:10px;border-radius:50%;border:1.5px solid {_BRG_FIX};display:inline-block;"></span>'
        f'<span style="{label}">FIX 定位端</span></div>'
        f'<div style="{item}">'
        f'<span style="width:10px;height:10px;border-radius:50%;border:1.5px solid {_BRG_FLT};display:inline-block;"></span>'
        f'<span style="{label}">FLT 浮动端</span></div>'
        f'<div style="{item}">'
        '<span style="width:12px;height:12px;border-radius:50%;background:#d4a843;color:#fff;'
        'font-size:9px;font-weight:700;display:inline-flex;align-items:center;justify-content:center;">!</span>'
        f'<span style="{label}">校核警告</span></div>'
        "</div>"
    )
```

`render_topology_html` 的 parts 初始列表中，在 `_render_zone_labels(),` 之后插入一行：

```python
        _render_legend(),
```

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `.venv/bin/python -m pytest tests/ui/test_topology.py -q` → PASS
Run: `.venv/bin/python -m pytest tests/ -q` → PASS

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/topology.py tests/ui/test_topology.py
git commit -m "feat: 拓扑画布图例"
```

---

### Task 6: 画布校核警告徽章

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`（新增 `build_block_warning_flags`）
- Modify: `src/epsloadpath/ui/topology.py`（`_render_card`/`_render_mesh` 增加 `warning` 参数；`render_topology_html` 增加 `warning_flags` 参数并透传）
- Modify: `src/epsloadpath/ui/app.py:1198-1230`（`_render_topology_column` 接线）
- Test: `tests/ui/test_topology_interaction.py`、`tests/ui/test_topology.py`

**Interfaces:**
- Consumes: `build_dual_pinion_block_results(input_data, result)`、`BlockResult.outputs["checks"]["warnings"]` 惯例（与 `build_summary_model` 同源）。
- Produces: `build_block_warning_flags(input_data: DualPinionInput, result: DualPinionResult | dict[str, BlockResult]) -> dict[str, bool]`；`render_topology_html(..., warning_flags: dict[str, bool] | None = None)`。

- [ ] **Step 1: 写失败测试**

`tests/ui/test_topology_interaction.py` 末尾追加：

```python
def test_block_warning_flags_reflect_checks(minimal_dual_pinion_input):
    """警告旗标从各 block 的 checks.warnings 推导。"""
    from epsloadpath.core.block import BlockResult
    from epsloadpath.ui.topology_interaction import build_block_warning_flags

    results = {
        "worm_mesh": BlockResult(outputs={"checks": {"warnings": ["接近自锁边界"]}}),
        "rack": BlockResult(outputs={"checks": {"warnings": []}}),
        "motor": BlockResult(outputs={}),
    }

    flags = build_block_warning_flags(minimal_dual_pinion_input, results)

    assert flags == {"worm_mesh": True, "rack": False, "motor": False}
```

`tests/ui/test_topology.py` 末尾追加：

```python
def test_warning_badges_rendered_for_flagged_blocks():
    """有校核警告的块在画布上渲染黄色徽章；图例中的示例不计入。"""
    html = render_topology_html({}, warning_flags={"worm_mesh": True, "rack": True})
    assert html.count('data-warning="1"') == 2

    plain = render_topology_html({})
    assert 'data-warning="1"' not in plain
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/ui/test_topology_interaction.py tests/ui/test_topology.py -q`
Expected: FAIL，`ImportError: cannot import name 'build_block_warning_flags'`

- [ ] **Step 3: 实现 topology_interaction.py**

在 `build_bearing_fix_flags` 之后新增：

```python
def build_block_warning_flags(
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> dict[str, bool]:
    """返回各计算 block 是否存在校核警告，用于画布徽章。"""
    block_results = build_dual_pinion_block_results(input_data, result)
    flags: dict[str, bool] = {}
    for block_id, block_result in block_results.items():
        checks = block_result.outputs.get("checks")
        flags[block_id] = bool(isinstance(checks, dict) and checks.get("warnings"))
    return flags
```

- [ ] **Step 4: 实现 topology.py**

4a. `_render_card` 签名增加关键字参数 `warning: bool = False`，并在 `parts.append("</div>")`（函数末尾闭合前）插入：

```python
    if warning:
        parts.append(
            '<div data-warning="1" style="position:absolute;top:4px;right:4px;width:15px;height:15px;'
            'border-radius:50%;background:#d4a843;color:#fff;font-size:10px;font-weight:700;'
            'display:flex;align-items:center;justify-content:center;">!</div>'
        )
    parts.append("</div>")
```

4b. `_render_mesh` 整体替换（签名增加 `warning: bool = False`；mesh 无 overflow:hidden，角标可外挂）：

```python
def _render_mesh(
    node_id: str,
    label: str,
    x: int,
    y: int,
    w: int,
    *,
    block_id: str | None = None,
    selected: bool = False,
    linked: bool = False,
    warning: bool = False,
) -> str:
    """生成独立的啮合组件。"""
    attrs = [f'data-node="{node_id}"']
    if block_id is not None:
        attrs.append(f'data-block="{block_id}"')
        if selected:
            attrs.append('data-selected="1"')
        if linked:
            attrs.append('data-linked="1"')
    cursor = "pointer" if block_id is not None else "default"
    badge = (
        '<div data-warning="1" style="position:absolute;top:-7px;right:-4px;width:15px;height:15px;'
        'border-radius:50%;background:#d4a843;color:#fff;font-size:10px;font-weight:700;'
        'display:flex;align-items:center;justify-content:center;">!</div>'
        if warning
        else ""
    )
    return (
        f'<div {" ".join(attrs)} '
        f'style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:34px;'
        f'cursor:{cursor};display:flex;flex-direction:column;'
        f'align-items:center;justify-content:center;">'
        f'<div style="width:100%;height:0;border-top:1px solid {_ACCENT};"></div>'
        f'<div style="font-size:11px;font-weight:700;color:{_ACCENT};'
        f'letter-spacing:1.5px;margin:3px 0;text-align:center;">{label}</div>'
        f'<div style="width:100%;height:0;border-top:1px solid {_ACCENT};"></div>'
        f"{badge}"
        f"</div>"
    )
```

4c. `render_topology_html` 签名增加 `warning_flags: dict[str, bool] | None = None`，函数体开头加 `flags = warning_flags or {}`；随后为 9 个计算 block 的渲染调用补 `warning=` 实参（block_id 与旗标 key 一致）：

- `_render_card(... block_id="driver_input" ...)` → `warning=flags.get("driver_input", False)`
- `motor` → `flags.get("motor", False)`
- `input_pinion_shaft` → `flags.get("input_pinion_shaft", False)`
- `worm_shaft` → `flags.get("worm_shaft", False)`
- `wheel_shaft` → `flags.get("wheel_shaft", False)`
- `rack` → `flags.get("rack", False)`
- `_render_mesh(... block_id="input_pinion_mesh" ...)` → `warning=flags.get("input_pinion_mesh", False)`
- `worm_mesh` → `flags.get("worm_mesh", False)`
- `assist_pinion_mesh` → `flags.get("assist_pinion_mesh", False)`

轴承（reaction 节点）与纯示意节点不接警告。

- [ ] **Step 5: 实现 app.py 接线**

`_render_topology_column` 中 `values = ...` 之后新增，并把 `render_topology_html` 调用补参：

```python
        warning_flags = (
            build_block_warning_flags(state.dual_input_data, state.dual_result)
            if state.dual_result is not None
            else {}
        )
```

```python
                    ui.html(
                        render_topology_html(
                            values,
                            selected_block_id=state.selection.selected_block_id,
                            linked_block_ids=linked_block_ids,
                            bearing_fix_flags=build_bearing_fix_flags(state.dual_input_data),
                            warning_flags=warning_flags,
                        )
                    )
```

app.py 的 topology_interaction import 块加入 `build_block_warning_flags`。

- [ ] **Step 6: 运行确认通过 + 全量回归**

Run: `.venv/bin/python -m pytest tests/ui/test_topology_interaction.py tests/ui/test_topology.py -q` → PASS
Run: `.venv/bin/python -m pytest tests/ -q` → PASS

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/topology.py src/epsloadpath/ui/app.py tests/ui/test_topology_interaction.py tests/ui/test_topology.py
git commit -m "feat: 画布校核警告徽章"
```

---

### Task 7: 可交互区分与数值格式统一

**Files:**
- Modify: `src/epsloadpath/ui/topology.py:61-67`（`_format_value`）、`78-166`（`_render_card` 静态样式）、`457-463`（画布 style 块）
- Test: `tests/ui/test_topology.py`

**Interfaces:**
- Consumes: 无。
- Produces: 静态节点标记 `data-static="1"`；画布数值千分位格式（与右栏 `:,.2f` 家族一致）。

- [ ] **Step 1: 写失败测试**

`tests/ui/test_topology.py` 末尾追加：

```python
def test_static_nodes_visually_muted_and_interactive_nodes_hoverable():
    """纯示意节点降饱和虚线边框并标记 data-static；可交互块有 hover 高亮。"""
    html = render_topology_html({})

    assert re.search(r'data-node="left_tie_rod" data-static="1"', html)
    assert re.search(r'data-node="rack_preload_left" data-static="1"', html)
    assert re.search(r'data-node="rack"[^>]*data-static="1"', html) is None
    assert "border:1px dashed" in html
    assert "[data-block]:hover" in html


def test_metric_values_use_thousands_separator():
    """画布数值与右栏一致使用千分位。"""
    html = render_topology_html(
        {
            "worm_shaft": {"fa_N": 2985.6},
            "rack": {"f_net_N": 5554.2},
            "input_pinion_shaft": {"fu_N": 87.5},
        }
    )
    assert "2,985.6" in html   # ≥100 → 千分位 + 1 位小数
    assert "5,554.2" in html
    assert "87.50" in html     # <100 → 2 位小数
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/ui/test_topology.py -q`
Expected: FAIL

- [ ] **Step 3: 实现**

3a. `_format_value` 替换（合并冗余分支 + 千分位）：

```python
def _format_value(v: float) -> str:
    """格式化数值：与右栏一致使用千分位，|v|≥100 保留 1 位小数，其余 2 位。"""
    if abs(v) >= 100:
        return f"{v:,.1f}"
    return f"{v:,.2f}"
```

3b. `_render_card` 中 attrs 与样式按是否可交互分流。attrs 构造改为：

```python
    attrs = [f'data-node="{node_id}"']
    if block_id is not None:
        attrs.append(f'data-block="{block_id}"')
        if selected:
            attrs.append('data-selected="1"')
        if linked:
            attrs.append('data-linked="1"')
    else:
        attrs.append('data-static="1"')
```

卡片开头 style 中的边框与背景改为条件值（替换原 `background:{_CARD_BG};border:1px solid {_BORDER};`）：

```python
    border_style = "solid" if block_id is not None else "dashed"
    card_bg = _CARD_BG if block_id is not None else "#f7f5f2"
```

```python
        f"background:{card_bg};border:1px {border_style} {_BORDER};border-radius:0;"
```

3c. `render_topology_html` 的 `<style>` 块追加 hover 规则：

```python
        "<style>"
        '[data-selected="1"]{outline:2px solid #cc0000;outline-offset:1px;}'
        '[data-linked="1"]{background:#faf3f0!important;}'
        "[data-block]:hover{box-shadow:0 0 0 2px rgba(204,0,0,0.18);}"
        "</style>",
```

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `.venv/bin/python -m pytest tests/ui/test_topology.py -q` → PASS
Run: `.venv/bin/python -m pytest tests/ -q` → PASS
（若 `test_topology_cards_use_separate_text_and_metric_bands` 等既有测试对旧格式有隐含依赖导致失败，按新格式更新其断言值。）

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/topology.py tests/ui/test_topology.py
git commit -m "feat: 画布可交互区分、hover 反馈与数值格式统一"
```

---

### Task 8: 批次1 整体回归与冒烟验证

**Files:**
- Create: `docs/reports/2026-07-11-stage1-workbench-batch1.md`
- Test: 全量 pytest + 手动冒烟

**Interfaces:**
- Consumes: Task 1-7 全部产出。
- Produces: 验收报告。

- [ ] **Step 1: 全量回归**

Run: `.venv/bin/python -m pytest tests/ -q`
Expected: PASS，0 failed

- [ ] **Step 2: 启动应用冒烟**

Run: `.venv/bin/python -m epsloadpath.ui.app`（NiceGUI 默认 http://localhost:8080）

冒烟清单（逐项确认）：

1. 改一个输入字段（如 Driver torque）→ 键入即见结果区置灰、chip 变"输入已修改 · 结果待更新"；
2. 字段失焦 → 自动重算，chip 变"已重新计算"，置灰消失；
3. 输入非法值（清空字段）失焦 → 顶栏出现校验失败横幅，chip"校验失败"；
4. 缩放浏览器窗口 → 画布自动适配无横向滚动；点"重置" → 恢复适配并居中；
5. 画布红虚线全部带箭头，方向沿 驾驶员/电机 → 齿条 → 拉杆；右上角图例齐全；
6. 拉杆/预紧衬套呈虚线边框浅底，hover 无红晕；计算块 hover 有红晕；
7. 若当前示例参数无 warnings，临时把蜗杆 mesh_efficiency 调低触发校核警告 → 对应块出现黄色"!"徽章（然后恢复示例参数）；
8. 拖动画布 → 刷新页面（同一会话标签）居中被抑制；关闭标签重开 → 自动居中恢复。

- [ ] **Step 3: 写验收报告**

创建 `docs/reports/2026-07-11-stage1-workbench-batch1.md`，内容：批次1 完成项清单（对照 roadmap 验收标准逐条勾选）、冒烟结果、遗留问题（如 select 控件提交路径的浏览器兼容性观察）、批次2 入口链接。

- [ ] **Step 4: Commit**

```bash
git add docs/reports/2026-07-11-stage1-workbench-batch1.md
git commit -m "docs: Stage1 工作台批次1验收报告"
```

---

## 执行注意事项

1. **任务顺序**：Task 1 → 2 有硬依赖（`is_state_dirty`）；Task 4 → 5 有语义依赖（图例描述箭头）；Task 3/6/7 相互独立，可并行。
2. **测试基线**：2026-07-11 计划编写时已验证基线全绿（`.venv/bin/python -m pytest tests/ -q` → 269 passed）。开工前重跑确认未漂移。
3. **`test_app_smoke.py` / `test_app_bind_js.py`** 使用 `nicegui.testing.user_simulation`，对签名变化敏感（Task 2 改了 `render_workbench` 形参），失败时按新签名更新断言而不是回退实现。
4. **不要顺手重构**：本批次刻意不动坐标常量与渲染架构，那是批次2 的范围（见 roadmap 5 节）。
