# 工作台布局重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 EPS Stage1 工作台改为「全宽三栏 + 底部 dock」纪律化布局:去留白、拓扑可缩放、左栏折叠且只装选中块输入、右栏只读标签页、接入轴受力图/Sweep/导出。

**Architecture:** 保持 NiceGUI + HTML 字符串渲染 + `render.refresh()` 单一真相源不变。所有"视图态"(缩放、折叠、栏宽、标签切换)走**客户端 JS/CSS**,不进服务端状态、不触发重算;服务端仍只负责数据渲染。新增两个纯函数模块(`shaft_layout_map.py`、`module_tree.py`)和一个客户端脚本模块(`workbench_layout.py`),`app.py` 只做装配与 CSS。

**Tech Stack:** Python 3.12, NiceGUI, pydantic, pytest。测试沿用本仓既有风格:对 `APP_CSS`、JS builder 输出、HTML builder 输出做**子串断言**,对纯逻辑函数做行为断言。

## Global Constraints

- 语言:所有注释/docstring 用中文,标识符用英文;参数名带单位后缀(`_mm`/`_N`/`_Nm`/`_deg`)。
- 视觉:Porsche 精密风 — 暖灰底 `#f2f0ed`、纯白卡片、`1px solid #d0ccc6` 边框、`#cc0000` 仅关键数值、数值用 monospace。本轮布局容器一律 **0 圆角、无重阴影**。
- 布局硬约束:**去掉 `max-width: 1260px`**、全宽铺满、无左右大留白;各栏定死 min/max(左 200–360px、右 300–460px、中吸收剩余、min 360px);拓扑缩放范围 `0.4–2.0`;左栏折叠为 36px rail;dock 可收起为 32px。
- `core/` 纯计算不依赖 UI;`ui/` 不含计算逻辑。
- commit message 英文,格式 `<type>: <description>`,每个 commit 只做一件事,结尾附:
  ```
  Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01Ahfb8drwrnFpFwUh6FFJpo
  ```
- 测试命令统一前缀:`PYTHONPATH=src .venv/bin/python -m pytest`。
- **测试现实提醒**:字符串/CSS 断言只能锁定"结构存在",锁不住"视觉/交互正确"(本仓历史反复踩过此坑)。因此每个装配类 Task 末尾都有**手动 smoke 步骤**,必须真启动 `python -m epsloadpath.ui.app` 并肉眼确认后才算完成。

## Codex 执行修订（必须优先于下方旧片段）

下方 Task 是 Claude 产出的初稿,其中部分代码片段与当前源码接线不完全一致。执行时以下修订为硬约束,若与后文片段冲突,以本节为准:

1. **左栏树必须真实选中联动**: `build_module_tree_html` 的树项使用 `data-tree-block="<block_id>"`,并在 `app.py` 中增加 `get_module_tree_bind_js(bridge_id)` 或等价桥接,把点击事件传回 `on_select_block`。不得只输出 `data-sel` 视觉标记。新增测试必须覆盖 JS 中存在 `data-tree-block`、`tree_select_event` 以及 `_render_input_column`/`render_workbench` 确实接收 `on_select_block`。
2. **树头条数值必须适配真实返回类型**: `build_dual_topology_block_values` 返回 `dict[str, dict[str, float]]`,模块树 builder 应接受嵌套 metric dict,选每块第一项渲染为 `label + value`,不能按 `dict[str, float]` 处理。测试用 `{"worm_shaft": {"fa_N": 2985.6}}`。
3. **拓扑缩放只能有一个 owner**: 现有 `get_topology_bind_js` 会自动写 `--topology-scale`;本轮应把 auto-fit 改成只设置基础适配变量(如 `--topology-fit-scale`)或只设置尺寸,手动缩放用独立变量(如 `--topology-user-scale`),最终 transform 使用 `calc(fit * user)` 或 JS 计算写入。不得让 resize 覆盖用户缩放/localStorage。放大后必须有真实 scroll area,建议外层 `.topology-scroll-area`,内层 `.topology-scale-frame` 的宽高随最终缩放更新。
4. **右栏标签页与 dock 标签页要对 NiceGUI DOM 做实测**: 若 `.props('data-rt-panel=out')` 不能生成可被 JS 选中的属性,必须改用 `ui.html` 外壳 + 原生 NiceGUI 元素分层,并用 Playwright/DOM eval 验证属性存在。
5. **Watch dock unpin 桥接必须沿用真实 NiceGUI API**: 当前拓扑桥接使用 `getHtmlElement(...)` + `dispatchEvent(new CustomEvent(...))`,不要写不存在的 `getElement`/`$emit`。`_dock_unpin_bind_js` 与模块树桥接都按这个模式实现。
6. **导出必须接 Markdown / JSON / Watch CSV 三项**: 使用 `export_block_markdown`, `export_block_json`, `export_watch_csv`。取结果必须调用 `build_dual_pinion_block_results(state.dual_input_data, state.dual_result)`,输入信息优先复用 `build_dual_pinion_static_inputs` + `_build_block_input_info_from_graph`;若 block 为轴承反力节点,导出源应映射到对应轴 block 或禁用当前块导出并给出明确提示。不得留下签名错误的 `build_dual_pinion_block_results(state.dual_result)`。
7. **Sweep 必须使用真实 dual-pinion graph 工厂**: 用 `_build_dual_pinion_graph_structure()` + `_set_static_inputs(graph, state.dual_input_data)` 构造 `AssemblyGraph` 工厂。扫描参数只列 `AssemblyGraph._static_inputs` 中可以直接 `set_input(block, param, float)` 的数值端口,优先 `driver_input.torque_Nm`、`motor.torque_Nm`;嵌套 dict/Pydantic 参数本轮不扫。按钮若无可扫参数必须显示禁用/提示,不得是死按钮。
8. **轴图容器和验收一致**: 若验收要求轴图随拓扑缩放,轴图必须放入同一个缩放 frame;若决定轴图不随拓扑缩放,必须更新验收文案和 smoke 标准。推荐同缩放 frame:拓扑 HTML + 轴图都在 `.topology-scale-frame` 里。
9. **旧测试契约需要同步更新**: 例如 `test_app_css_clips_scaled_topology_without_horizontal_scroll` 当前断言 `overflow: hidden`,与新 spec 冲突,应改成断言可滚动/可平移。更新旧断言时必须说明这是合理契约变更,不是绕测试。
10. **UI 最终必须 Playwright 实测**: 1440px/1920px 量 `.stage1-shell` 宽度接近 viewport、`.col-mid` 随 1920px 变宽;点击树项选中 block;缩放按钮改变 scale 且刷新后保留;Pin/Unpin、导出下载、Sweep 执行均有反馈。

## 文件结构

新增:
- `src/epsloadpath/ui/workbench_layout.py` — 客户端布局脚本与工具条 HTML builder(缩放、拖拽栏宽、折叠、右栏/dock 标签切换、localStorage 持久化)。
- `src/epsloadpath/ui/module_tree.py` — `build_module_tree_html`,左栏模块树 HTML。
- `src/epsloadpath/ui/shaft_layout_map.py` — `build_shaft_layout`,由输入 schema 构造 `ShaftLayout`。
- 测试:`tests/ui/test_workbench_layout.py`、`tests/ui/test_module_tree.py`、`tests/ui/test_shaft_layout_map.py`。

修改:
- `src/epsloadpath/ui/app.py` — `APP_CSS`(全宽/栏宽/dock/视觉纪律)、`render()`(app-shell + dock 装配)、`_render_input_column`→左栏(树+上下文输入)、`_render_detail_column`→右栏(标签页、去输入、Watch 迁出)、`_render_topology_column`(缩放工具条+轴图内嵌)、新增 dock 装配。
- `tests/ui/test_app_logic.py` — 新增 CSS 约束断言。

---

## Task 1: 全宽 app-shell 与三栏栏宽约束(CSS)

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`APP_CSS` 常量,`.stage1-shell`/`.workbench-grid` 段)
- Test: `tests/ui/test_app_logic.py`

**Interfaces:**
- Consumes: 无
- Produces: `APP_CSS` 中含 `.workbench-cols`(flex 容器)、`.col-left`/`.col-mid`/`.col-right`、`.wb-handle`、`.col-left.collapsed`;`.stage1-shell` 不再含 `max-width: 1260px`。

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_app_logic.py` 末尾追加:

```python
def test_app_css_is_full_width_without_1260_cap():
    # 全宽铺满:shell 不再限制 1260px
    assert "max-width: 1260px" not in APP_CSS
    assert ".stage1-shell" in APP_CSS


def test_app_css_defines_flex_three_columns_with_bounds():
    # 三栏改 flex,左右定宽可折叠,中栏吸收剩余
    assert ".workbench-cols" in APP_CSS
    assert ".col-left" in APP_CSS
    assert ".col-mid" in APP_CSS
    assert ".col-right" in APP_CSS
    assert ".wb-handle" in APP_CSS
    assert ".col-left.collapsed" in APP_CSS
    assert "min-width: 360px" in APP_CSS  # 中栏 hero 最小宽
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_logic.py::test_app_css_defines_flex_three_columns_with_bounds -v`
Expected: FAIL(`.workbench-cols` 不在 APP_CSS)

- [ ] **Step 3: 改 CSS**

在 `app.py` 的 `APP_CSS` 中,把 `.stage1-shell` 段替换为全宽 app-shell,并把旧 `.workbench-grid` 段替换为新的 flex 三栏。

将:
```css
.stage1-shell {
  max-width: 1260px;
  margin: 0 auto;
  padding: 32px 9px 56px;
}
```
替换为:
```css
.stage1-shell {
  width: 100%;
  margin: 0;
  padding: 14px 20px 10px;
  height: 100vh;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
```

将:
```css
.workbench-grid {
  display: grid;
  grid-template-columns: 340px minmax(0, 1fr) 380px;
  gap: 16px;
  align-items: start;
}
.workbench-column {
  min-width: 0;
}
.workbench-grid .form-horizontal {
  grid-template-columns: 1fr;
}
```
替换为:
```css
.workbench-cols {
  display: flex;
  align-items: stretch;
  flex: 1;
  min-height: 0;
  gap: 0;
}
.workbench-column {
  min-width: 0;
  overflow: auto;
  background: #fff;
  border: 1px solid #d0ccc6;
}
.col-left {
  width: var(--col-left-w, 260px);
  flex: none;
  transition: width 0.12s;
}
.col-left.collapsed {
  width: 36px;
}
.col-mid {
  flex: 1;
  min-width: 360px;
  display: flex;
  flex-direction: column;
  background: #f2f0ed;
}
.col-right {
  width: var(--col-right-w, 360px);
  flex: none;
  display: flex;
  flex-direction: column;
}
.wb-handle {
  width: 6px;
  flex: none;
  cursor: col-resize;
  background: #e7e4df;
  border-left: 1px solid #d0ccc6;
  border-right: 1px solid #d0ccc6;
}
.wb-handle:hover {
  background: rgba(204, 0, 0, 0.5);
}
.workbench-cols .form-horizontal {
  grid-template-columns: 1fr;
}
```

同时把 `.module-card, .detail-card, .form-card` 段的 `border-radius: 5px;` 改为 `border-radius: 0;`,`box-shadow: 0 8px 20px rgba(0,0,0,0.1);` 改为 `box-shadow: none;`(视觉纪律:去重阴影/圆角)。

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_logic.py -v`
Expected: PASS(含两条新用例)

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_logic.py
git commit -m "feat: full-width flex workbench shell with bounded columns"
```

---

## Task 2: 底部 dock 外壳 + 视图态 JS(缩放/拖拽/折叠/标签)

本任务建立 `workbench_layout.py`:所有客户端视图态脚本 + dock/工具条 HTML,并加 dock/工具条相关 CSS。dock 内容留空占位,后续任务填充。

**Files:**
- Create: `src/epsloadpath/ui/workbench_layout.py`
- Create: `tests/ui/test_workbench_layout.py`
- Modify: `src/epsloadpath/ui/app.py`(`APP_CSS` 追加 dock/工具条/标签样式)

**Interfaces:**
- Produces:
  - `build_zoom_toolbar_html() -> str` — 含 `id="topo-zoom-in"`、`topo-zoom-out`、`topo-zoom-reset`、`topo-zoom-level` 的工具条。
  - `build_dock_shell_html(active_tab: str, watch_html: str, sweep_html: str, export_html: str) -> str` — 含三标签 `data-dock-tab="watch|sweep|export"` 与三面板 `data-dock-panel=...`,`active_tab` 对应面板/标签加 `active` 类;含收起按钮 `id="dock-toggle"`。
  - `get_workbench_layout_js() -> str` — 一段 JS 字符串,负责:拓扑缩放(读写 `--topology-scale`,范围 0.4–2.0,step 0.15)、拖拽 `.wb-handle` 改 `--col-left-w`/`--col-right-w`(clamp 左 200–360、右 300–460)、左栏折叠(`#left-collapse` 切 `.collapsed`)、右栏标签切换(`[data-rt-tab]`↔`[data-rt-panel]`)、dock 标签切换(`[data-dock-tab]`↔`[data-dock-panel]`)、dock 收起(`#dock-toggle` 切 `.collapsed`)、并用 `localStorage` 持久化栏宽/缩放/折叠态,页面重建后重放。

- [ ] **Step 1: 写失败测试**

创建 `tests/ui/test_workbench_layout.py`:

```python
from epsloadpath.ui.workbench_layout import (
    build_zoom_toolbar_html,
    build_dock_shell_html,
    get_workbench_layout_js,
)


def test_zoom_toolbar_has_three_controls():
    html = build_zoom_toolbar_html()
    assert 'id="topo-zoom-in"' in html
    assert 'id="topo-zoom-out"' in html
    assert 'id="topo-zoom-reset"' in html
    assert 'id="topo-zoom-level"' in html


def test_dock_shell_marks_active_tab_and_panels():
    html = build_dock_shell_html("sweep", "W", "S", "E")
    assert 'data-dock-tab="watch"' in html
    assert 'data-dock-tab="sweep"' in html
    assert 'data-dock-tab="export"' in html
    assert 'data-dock-panel="sweep"' in html
    # active_tab=sweep → sweep 标签带 active
    assert 'data-dock-tab="sweep" class="dock-tab active"' in html
    assert 'id="dock-toggle"' in html
    assert ">W<" in html and ">S<" in html and ">E<" in html


def test_layout_js_covers_zoom_resize_collapse_tabs():
    js = get_workbench_layout_js()
    assert "--topology-scale" in js
    assert "--col-left-w" in js
    assert "--col-right-w" in js
    assert "data-rt-tab" in js
    assert "data-dock-tab" in js
    assert "localStorage" in js
    # 缩放上下限
    assert "0.4" in js and "2" in js
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_workbench_layout.py -v`
Expected: FAIL(`ModuleNotFoundError: workbench_layout`)

- [ ] **Step 3: 实现 `workbench_layout.py`**

```python
"""工作台客户端视图态:缩放、拖拽栏宽、折叠、标签切换(不触发服务端重算)。"""
from __future__ import annotations


def build_zoom_toolbar_html() -> str:
    """拓扑缩放工具条。"""
    return (
        '<div class="topo-toolbar">'
        '<span class="topo-toolbar-label">拓扑</span>'
        '<button id="topo-zoom-out" class="zbtn">−</button>'
        '<button id="topo-zoom-in" class="zbtn">+</button>'
        '<button id="topo-zoom-reset" class="zbtn zbtn-wide">重置</button>'
        '<span id="topo-zoom-level" class="topo-zoom-level">100%</span>'
        '<span class="topo-toolbar-hint">载荷路径 · 选中轴显示受力图</span>'
        '</div>'
    )


def build_dock_shell_html(
    active_tab: str,
    watch_html: str,
    sweep_html: str,
    export_html: str,
) -> str:
    """底部 dock 外壳:三标签 + 三面板 + 收起按钮。"""
    def tab(key: str, text: str) -> str:
        cls = "dock-tab active" if key == active_tab else "dock-tab"
        return f'<div data-dock-tab="{key}" class="{cls}">{text}</div>'

    def panel(key: str, inner: str) -> str:
        cls = "dock-panel active" if key == active_tab else "dock-panel"
        return f'<div data-dock-panel="{key}" class="{cls}">{inner}</div>'

    return (
        '<div class="dock-head">'
        + tab("watch", "WATCH 监视")
        + tab("sweep", "SWEEP 扫描")
        + tab("export", "导出")
        + '<div id="dock-toggle" class="dock-toggle">▾ 收起</div>'
        + '</div>'
        + '<div class="dock-body">'
        + panel("watch", watch_html)
        + panel("sweep", sweep_html)
        + panel("export", export_html)
        + '</div>'
    )


def get_workbench_layout_js() -> str:
    """客户端视图态脚本。幂等:重复注入不叠加监听(用 dataset 标记)。"""
    return """
(function(){
  const root = document.documentElement;
  const LS = window.localStorage;
  // ---- 恢复持久化 ----
  const savedScale = parseFloat(LS.getItem('eps.topoScale') || '1');
  const savedL = LS.getItem('eps.colLeftW');
  const savedR = LS.getItem('eps.colRightW');
  root.style.setProperty('--topology-scale', String(savedScale));
  if (savedL) root.style.setProperty('--col-left-w', savedL);
  if (savedR) root.style.setProperty('--col-right-w', savedR);
  const zlvl = document.getElementById('topo-zoom-level');
  if (zlvl) zlvl.textContent = Math.round(savedScale*100) + '%';
  const leftCol = document.querySelector('.col-left');
  if (leftCol && LS.getItem('eps.leftCollapsed') === '1') leftCol.classList.add('collapsed');

  function setScale(s){
    s = Math.max(0.4, Math.min(2, s));
    root.style.setProperty('--topology-scale', String(s));
    LS.setItem('eps.topoScale', String(s));
    if (zlvl) zlvl.textContent = Math.round(s*100) + '%';
  }
  function curScale(){ return parseFloat(getComputedStyle(root).getPropertyValue('--topology-scale')) || 1; }

  // ---- 事件委托:一次性绑定到 document ----
  if (!document.body.dataset.epsLayoutBound){
    document.body.dataset.epsLayoutBound = '1';
    document.addEventListener('click', function(e){
      const t = e.target;
      if (t.closest('#topo-zoom-in')) setScale(curScale()+0.15);
      else if (t.closest('#topo-zoom-out')) setScale(curScale()-0.15);
      else if (t.closest('#topo-zoom-reset')) setScale(1);
      else if (t.closest('#left-collapse')){
        const c = document.querySelector('.col-left');
        c.classList.toggle('collapsed');
        LS.setItem('eps.leftCollapsed', c.classList.contains('collapsed')?'1':'0');
      }
      else if (t.closest('.col-left-rail')){
        const c = document.querySelector('.col-left');
        c.classList.remove('collapsed');
        LS.setItem('eps.leftCollapsed','0');
      }
      else if (t.closest('#dock-toggle')){
        const d = document.querySelector('.wb-dock');
        d.classList.toggle('collapsed');
        t.closest('#dock-toggle').textContent = d.classList.contains('collapsed')?'▴ 展开':'▾ 收起';
      }
      const rt = t.closest('[data-rt-tab]');
      if (rt){
        const k = rt.getAttribute('data-rt-tab');
        document.querySelectorAll('[data-rt-tab]').forEach(x=>x.classList.toggle('active', x===rt));
        document.querySelectorAll('[data-rt-panel]').forEach(x=>x.classList.toggle('active', x.getAttribute('data-rt-panel')===k));
      }
      const dt = t.closest('[data-dock-tab]');
      if (dt){
        const k = dt.getAttribute('data-dock-tab');
        document.querySelectorAll('[data-dock-tab]').forEach(x=>x.classList.toggle('active', x===dt));
        document.querySelectorAll('[data-dock-panel]').forEach(x=>x.classList.toggle('active', x.getAttribute('data-dock-panel')===k));
      }
    });
    // ---- 拖拽栏宽 ----
    document.addEventListener('pointerdown', function(e){
      const h = e.target.closest('.wb-handle');
      if (!h) return;
      e.preventDefault();
      const side = h.getAttribute('data-side');
      const col = document.querySelector(side==='L'?'.col-left':'.col-right');
      const startX = e.clientX, startW = col.getBoundingClientRect().width;
      const lo = side==='L'?200:300, hi = side==='L'?360:460;
      function mv(ev){
        let w = side==='L'? startW+(ev.clientX-startX) : startW-(ev.clientX-startX);
        w = Math.max(lo, Math.min(hi, w));
        root.style.setProperty(side==='L'?'--col-left-w':'--col-right-w', w+'px');
        LS.setItem(side==='L'?'eps.colLeftW':'eps.colRightW', w+'px');
      }
      function up(){ document.removeEventListener('pointermove', mv); document.removeEventListener('pointerup', up); }
      document.addEventListener('pointermove', mv);
      document.addEventListener('pointerup', up);
    });
  }
})();
"""
```

- [ ] **Step 4: 加 dock/工具条/标签 CSS**

在 `app.py` 的 `APP_CSS` 末尾(闭合 `"""` 前)追加:

```css
.topo-toolbar {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 7px 12px;
  border-bottom: 1px solid #d0ccc6;
  background: #fff;
  font-size: 11px;
  color: #888;
}
.topo-toolbar-hint { margin-left: auto; color: #aaa; }
.zbtn {
  border: 1px solid #d0ccc6; background: #fff; height: 22px; min-width: 24px;
  cursor: pointer; font-size: 13px; padding: 0 6px; color: #555;
}
.zbtn:hover { border-color: #cc0000; color: #cc0000; }
.zbtn-wide { font-size: 11px; }
.topo-zoom-level { font-family: "SF Mono", monospace; color: #aaa; }
.col-left-rail {
  display: none; writing-mode: vertical-rl; padding: 10px 0;
  color: #aaa; letter-spacing: 3px; font-size: 10px; text-align: center; cursor: pointer;
}
.col-left.collapsed .col-left-rail { display: block; }
.col-left.collapsed .col-left-body { display: none; }
.wb-dock {
  flex: none; height: 180px; border: 1px solid #d0ccc6; background: #f2f0ed;
  display: flex; flex-direction: column; transition: height 0.12s;
}
.wb-dock.collapsed { height: 32px; }
.dock-head {
  display: flex; align-items: center; height: 32px; flex: none;
  border-bottom: 1px solid #d0ccc6; background: #fff;
}
.dock-tab {
  padding: 0 14px; height: 100%; display: inline-flex; align-items: center;
  cursor: pointer; font-size: 11px; color: #888; border-right: 1px solid #d0ccc6; letter-spacing: 1px;
}
.dock-tab.active { color: #000; font-weight: 700; background: #f2f0ed; }
.dock-toggle { margin-left: auto; padding: 0 12px; cursor: pointer; color: #888; font-size: 12px; }
.dock-body { flex: 1; overflow: auto; padding: 10px 14px; }
.wb-dock.collapsed .dock-body { display: none; }
.dock-panel { display: none; }
.dock-panel.active { display: block; }
.rt-tabs { display: flex; border-bottom: 1px solid #d0ccc6; flex: none; }
.rt-tab {
  padding: 7px 14px; cursor: pointer; font-size: 12px;
  border-right: 1px solid #d0ccc6; color: #888;
}
.rt-tab.active { background: #000; color: #fff; font-weight: 700; }
.rt-panel { display: none; }
.rt-panel.active { display: block; }
```

- [ ] **Step 5: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_workbench_layout.py -v`
Expected: PASS(3 条)

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/workbench_layout.py tests/ui/test_workbench_layout.py src/epsloadpath/ui/app.py
git commit -m "feat: client-side workbench layout controls and dock shell"
```

---

## Task 3: 装配 app-shell(三栏 flex + 分隔条 + dock + 注入 JS)

把 `render()` 从 `workbench-grid` 三列改为 `workbench-cols`(左 handle 中 handle 右)+ 底部 `wb-dock`,并注入 `get_workbench_layout_js()`。本任务只搭骨架:dock 三面板暂用占位(Watch 沿用现有 `_render_watch_panel` 生成的 HTML,Sweep/导出占位空串),左右列内容沿用现有渲染函数(下游任务再改内部)。

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`render()` 内 `stage1-shell` 装配段、import)
- Test: `tests/ui/test_app_smoke.py`(结构断言)+ 手动 smoke

**Interfaces:**
- Consumes: `workbench_layout.build_zoom_toolbar_html/build_dock_shell_html/get_workbench_layout_js`(Task 2)
- Produces: 页面 DOM 含 `.workbench-cols`、两个 `.wb-handle[data-side]`、`.wb-dock`、并 `ui.run_javascript(get_workbench_layout_js())`。

- [ ] **Step 1: 写失败测试**

`tests/ui/test_app_smoke.py` 追加(该文件已有 import `app_module`;若无则加 `import epsloadpath.ui.app as app_module`):

```python
def test_render_source_uses_flex_cols_and_dock():
    import inspect
    src = inspect.getsource(app_module.render_workbench)
    assert "workbench-cols" in src
    assert "wb-handle" in src
    assert 'data-side="L"' in src
    assert 'data-side="R"' in src
    assert "wb-dock" in src
    assert "get_workbench_layout_js" in src
```

> 说明:把当前 `render()` 内联闭包中的三栏装配抽成模块级函数 `render_workbench(ui, state, ...)` 以便 `inspect.getsource` 断言;若保持内联闭包则改为对 `inspect.getsource(app_module.main)` 断言同样子串。

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py::test_render_source_uses_flex_cols_and_dock -v`
Expected: FAIL

- [ ] **Step 3: 改装配**

在 `app.py` 顶部 import 追加:
```python
from epsloadpath.ui.workbench_layout import (
    build_zoom_toolbar_html,
    build_dock_shell_html,
    get_workbench_layout_js,
)
```

把 `render()` 内:
```python
            with ui.element("div").classes("stage1-shell"):
                _render_hero(ui, state, on_reset, on_recalculate)
                if state.error_message:
                    ui.html(f'<div class="error-banner">{state.error_message}</div>')
                if state.dual_result is not None:
                    with ui.element("div").classes("workbench-grid"):
                        _render_input_column(ui, state, on_recalculate, on_reset, on_select_group)
                        _render_topology_column(ui, state, linked_block_ids, _handle_bridge_event)
                        _render_detail_column(ui, state, detail_model, summary, on_pin, on_unpin, on_select_block)
```
替换为:
```python
            with ui.element("div").classes("stage1-shell"):
                _render_hero(ui, state, on_reset, on_recalculate)
                if state.error_message:
                    ui.html(f'<div class="error-banner">{state.error_message}</div>')
                if state.dual_result is not None:
                    render_workbench(
                        ui, state, detail_model, summary, linked_block_ids,
                        on_recalculate, on_reset, on_select_group,
                        on_pin, on_unpin, on_select_block, _handle_bridge_event,
                    )
                    ui.run_javascript(get_workbench_layout_js())
```

新增模块级函数(放在 `_render_input_column` 之前):
```python
def render_workbench(
    ui: Any,
    state: WorkbenchState,
    detail_model: DetailModel | None,
    summary: list[SummaryEntry],
    linked_block_ids: tuple[str, ...],
    on_recalculate: Callable[[], None],
    on_reset: Callable[[], None],
    on_select_group: Callable[[str], None],
    on_pin: Callable[[WatchItem], None],
    on_unpin: Callable[[str], None],
    on_select_block: Callable[[str], None],
    bridge_handler: Callable[[Any], None],
) -> None:
    """三栏 flex + 分隔条 + 底部 dock 装配。"""
    with ui.element("div").classes("workbench-cols"):
        _render_input_column(ui, state, on_recalculate, on_reset, on_select_group)
        ui.html('<div class="wb-handle" data-side="L"></div>')
        _render_topology_column(ui, state, linked_block_ids, bridge_handler)
        ui.html('<div class="wb-handle" data-side="R"></div>')
        _render_detail_column(ui, state, detail_model, summary, on_pin, on_unpin, on_select_block)
    _render_dock(ui, state, on_unpin)


def _render_dock(ui: Any, state: WorkbenchState, on_unpin: Callable[[str], None]) -> None:
    """底部 dock:本任务先挂 Watch,Sweep/导出占位。"""
    from epsloadpath.ui.watch_panel import render_watch_panel_html
    watch_html = render_watch_panel_html(state.watch_state)
    shell = build_dock_shell_html(
        active_tab="watch",
        watch_html=watch_html,
        sweep_html='<div class="dock-placeholder">Sweep 待接线</div>',
        export_html='<div class="dock-placeholder">导出 待接线</div>',
    )
    with ui.element("div").classes("wb-dock"):
        ui.html(shell)
```

> 注:`_render_detail_column` 内原本调用 `_render_watch_panel`,Task 8 才移除;本任务 Watch 会短暂同时出现在右栏和 dock,属过渡态,Task 8 收口。

- [ ] **Step 4: 运行验证通过 + 全量回归**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/ -v`
Expected: PASS(新用例通过;既有用例若因装配函数改名失败,按 Step 1 说明调整断言目标)

- [ ] **Step 5: 手动 smoke(强制)**

```bash
PYTHONPATH=src .venv/bin/python -m epsloadpath.ui.app
```
浏览器打开 `http://127.0.0.1:8080`,肉眼确认:① 内容全宽铺满无左右大留白;② 三栏之间有灰色分隔条,拖动可改左右栏宽;③ 底部出现 dock 且"收起/展开"可切;④ 拓扑工具条出现(缩放下个任务生效)。确认后 Ctrl-C 关闭。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_smoke.py
git commit -m "feat: assemble full-width workbench shell with dock"
```

---

## Task 4: 拓扑缩放工具条接入中栏

把缩放工具条挂进中栏顶部,并确保容器 `overflow: auto` 支持平移。缩放 JS 已在 Task 2 就绪。

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`_render_topology_column`、`.topology-container` CSS)
- Test: `tests/ui/test_app_smoke.py` + 手动 smoke

**Interfaces:**
- Consumes: `build_zoom_toolbar_html`(Task 2)、`--topology-scale`(既有)
- Produces: 中栏 DOM 顶部含 `.topo-toolbar`;`.topology-container` 由 `overflow: hidden` 改 `auto`。

- [ ] **Step 1: 写失败测试**

```python
def test_topology_column_has_zoom_toolbar():
    import inspect
    src = inspect.getsource(app_module._render_topology_column)
    assert "build_zoom_toolbar_html" in src


def test_topology_container_allows_pan():
    from epsloadpath.ui.app import APP_CSS
    # 平移兜底:容器可滚动,不再裁切
    assert "overflow: hidden" not in APP_CSS.split(".topology-container")[1].split("}")[0]
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py::test_topology_column_has_zoom_toolbar -v`
Expected: FAIL

- [ ] **Step 3: 实现**

`.topology-container` CSS 段的 `overflow: hidden;` 改为 `overflow: auto;`。

`_render_topology_column` 改为先出工具条,再出可滚动画布区:
```python
def _render_topology_column(
    ui: Any,
    state: WorkbenchState,
    linked_block_ids: tuple[str, ...],
    bridge_handler: Callable[[Any], None],
) -> None:
    """渲染三栏中间拓扑列:缩放工具条 + 可缩放/平移画布。"""
    with ui.element("div").classes("workbench-column col-mid"):
        ui.html(build_zoom_toolbar_html())
        with ui.element("div").classes("topology-container"):
            values = build_dual_topology_block_values(state.dual_result) if state.dual_result is not None else {}
            ui.html(
                render_topology_html(
                    values,
                    selected_block_id=state.selection.selected_block_id,
                    linked_block_ids=linked_block_ids,
                    bearing_fix_flags=build_bearing_fix_flags(state.dual_input_data),
                )
            )
            bridge = ui.element("div").style("display:none")
            bridge.on("block_event", bridge_handler, ["detail"])
            bind_js = get_topology_bind_js(bridge.id)
            ui.run_javascript(bind_js)
```

> 注:原中栏用 `classes("workbench-column topology-container")`,现拆成外层 `col-mid` + 内层 `topology-container`,与 Task 1 的 `.col-mid { display:flex; flex-direction:column }` 配合,让工具条固定、画布区吸收剩余高度并滚动。

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py tests/ui/test_topology.py -v`
Expected: PASS

- [ ] **Step 5: 手动 smoke(强制)**

启动 app,确认 ⊕/⊖/重置 改变拓扑大小、百分比同步更新、放大后可在中栏内拖动滚动查看;刷新页面后缩放/栏宽保持(localStorage)。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_smoke.py
git commit -m "feat: wire topology zoom toolbar and pannable canvas"
```

---

## Task 5: 模块树 HTML builder

**Files:**
- Create: `src/epsloadpath/ui/module_tree.py`
- Create: `tests/ui/test_module_tree.py`

**Interfaces:**
- Produces: `build_module_tree_html(blocks, selected_block_id, values) -> str`,其中 `blocks: list[tuple[str, str]]`(block_id, 显示名),`values: dict[str, float]`(块头条数值,来自 `build_dual_topology_block_values`),选中项加 `tree-item selected`。含"系统模板/模块/工况"分节标题,及左栏折叠触发 `id="left-collapse"` 与竖 rail `class="col-left-rail"`。

- [ ] **Step 1: 写失败测试**

```python
from epsloadpath.ui.module_tree import build_module_tree_html


def test_module_tree_marks_selected_and_sections():
    blocks = [("motor", "电机"), ("worm_mesh", "蜗杆蜗轮副"), ("rack", "齿条")]
    html = build_module_tree_html(blocks, "worm_mesh", {"worm_mesh": 87.2})
    assert "系统模板" in html
    assert "模块" in html
    assert "工况" in html
    assert 'data-sel="worm_mesh"' in html
    assert "tree-item selected" in html  # 选中项高亮
    assert 'id="left-collapse"' in html
    assert 'class="col-left-rail"' in html
    # 未选中项不带 selected
    assert 'data-sel="motor"' in html


def test_module_tree_renders_headline_value():
    html = build_module_tree_html([("worm_mesh", "蜗杆蜗轮副")], "worm_mesh", {"worm_mesh": 87.234})
    assert "87.23" in html  # 两位小数
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_module_tree.py -v`
Expected: FAIL(模块不存在)

- [ ] **Step 3: 实现 `module_tree.py`**

```python
"""左栏模块树 HTML 渲染。"""
from __future__ import annotations

from typing import Sequence


def build_module_tree_html(
    blocks: Sequence[tuple[str, str]],
    selected_block_id: str | None,
    values: dict[str, float],
) -> str:
    """渲染左栏导航树:系统模板 / 模块(可选中) / 工况。

    参数:
        blocks: (block_id, 显示名) 序列,按拓扑顺序
        selected_block_id: 当前选中块,None 表示无选中
        values: 各块头条数值,用于树项右侧显示
    """
    head = (
        '<div class="colhead">'
        '<span class="colhead-label">导航 + 输入</span>'
        '<button id="left-collapse" class="cbtn">« 折叠</button>'
        '</div>'
        '<div class="col-left-rail">导航 · 输入 »</div>'
    )
    parts = ['<div class="col-left-body">']
    parts.append('<div class="tree-sec">系统模板</div>')
    parts.append('<div class="tree-item"><span>双小齿轮 EPS 模板</span></div>')
    parts.append('<div class="tree-sec">模块</div>')
    for block_id, name in blocks:
        cls = "tree-item selected" if block_id == selected_block_id else "tree-item"
        val = values.get(block_id)
        num = f'<span class="tree-num">{val:,.2f}</span>' if isinstance(val, (int, float)) else ""
        parts.append(f'<div data-sel="{block_id}" class="{cls}"><span>{name}</span>{num}</div>')
    parts.append('<div class="tree-sec">工况</div>')
    parts.append('<div class="tree-item"><span>示例工况 · 静态</span></div>')
    parts.append('<div class="tree-item"><span>准静态扫描</span></div>')
    parts.append('</div>')
    return head + "".join(parts)
```

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_module_tree.py -v`
Expected: PASS

- [ ] **Step 5: 加树 CSS**

在 `APP_CSS` 末尾追加:
```css
.colhead {
  padding: 8px 12px; border-bottom: 1px solid #d0ccc6; letter-spacing: 2px;
  font-size: 10px; color: #aaa; text-transform: uppercase; display: flex; align-items: center; gap: 8px;
}
.cbtn { margin-left: auto; border: 1px solid #d0ccc6; background: #fff; cursor: pointer; font-size: 11px; padding: 1px 7px; color: #888; }
.cbtn:hover { border-color: #cc0000; color: #cc0000; }
.tree-sec { letter-spacing: 2px; font-size: 9px; color: #aaa; text-transform: uppercase; margin: 12px 0 3px; padding: 0 12px; }
.tree-item { padding: 6px 12px; cursor: pointer; border-left: 2px solid transparent; font-size: 12.5px; display: flex; justify-content: space-between; }
.tree-item:hover { background: #f2f0ed; }
.tree-item.selected { border-left-color: #cc0000; background: #fff5f5; font-weight: 700; }
.tree-num { font-size: 10px; color: #cc0000; font-family: "SF Mono", monospace; }
```

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/module_tree.py tests/ui/test_module_tree.py src/epsloadpath/ui/app.py
git commit -m "feat: add left column module tree html builder"
```

---

## Task 6: 左栏重构为「树 + 选中块输入」

左栏改为:模块树(Task 5)+ 下方只渲染选中块所属表单组的输入(消除全量长条与左右重复)。用既有 `form_group_for_block` 得到选中块的表单组;新增纯函数 `visible_input_group_for_selection` 决定显示哪个组。

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`_render_input_column`、新增 `visible_input_group_for_selection`)
- Test: `tests/ui/test_app_logic.py`

**Interfaces:**
- Consumes: `build_module_tree_html`(Task 5)、`form_group_for_block`(既有 `block_form_map`)、`build_dual_topology_block_values`(既有)
- Produces: `visible_input_group_for_selection(state) -> str | None`(选中块→表单组 key,无选中或未知块→None);`_render_input_column` 只渲染该组表单。

- [ ] **Step 1: 写失败测试**

```python
def test_visible_input_group_follows_selection():
    from epsloadpath.ui.app import visible_input_group_for_selection, handle_topology_event, build_initial_state
    state = build_initial_state()
    # 无选中 → None
    assert visible_input_group_for_selection(state) is None
    # 选中 worm_mesh → worm_mesh 组
    state = handle_topology_event(state, block_id="worm_mesh", click_type="click")
    assert visible_input_group_for_selection(state) == "worm_mesh"
    # 选中 worm_shaft → worm_support 组
    state = handle_topology_event(state, block_id="worm_shaft", click_type="click")
    assert visible_input_group_for_selection(state) == "worm_support"


def test_input_column_source_renders_tree_and_single_group():
    import inspect
    src = inspect.getsource(app_module._render_input_column)
    assert "build_module_tree_html" in src
    assert "visible_input_group_for_selection" in src
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_logic.py::test_visible_input_group_follows_selection -v`
Expected: FAIL(函数不存在)

- [ ] **Step 3: 实现**

在 `app.py` import 追加:
```python
from epsloadpath.ui.module_tree import build_module_tree_html
```

新增纯函数:
```python
def visible_input_group_for_selection(state: WorkbenchState) -> str | None:
    """由选中块反查应显示的输入表单组 key。无选中/未知块返回 None。"""
    selected = state.selection.selected_block_id
    if selected is None:
        return None
    return form_group_for_block(selected)


def _dual_block_display_names() -> list[tuple[str, str]]:
    """左栏树的 (block_id, 显示名) 列表,按拓扑顺序。"""
    return [
        ("driver_input", "输入小齿轮轴"),
        ("motor", "电机"),
        ("worm_mesh", "蜗杆蜗轮副"),
        ("worm_shaft", "蜗杆轴"),
        ("wheel_shaft", "助力小齿轮轴"),
        ("assist_pinion_mesh", "助力齿轮齿条啮合"),
        ("rack", "齿条"),
    ]
```

把 `_render_input_column` 改为:
```python
def _render_input_column(
    ui: Any,
    state: WorkbenchState,
    on_recalculate: Callable[[], None],
    on_reset: Callable[[], None],
    on_select_group: Callable[[str], None],
) -> None:
    """左栏:模块树(导航)+ 选中块输入(可编辑)。"""
    with ui.element("div").classes("workbench-column col-left"):
        values = build_dual_topology_block_values(state.dual_result) if state.dual_result is not None else {}
        ui.html(build_module_tree_html(_dual_block_display_names(), state.selection.selected_block_id, values))
        group_key = visible_input_group_for_selection(state)
        if group_key is not None:
            with ui.element("div").classes("col-left-input"):
                _render_input_group(ui, state, group_key, on_recalculate, on_select_group)
        with ui.element("div").classes("col-left-actions"):
            ui.button("恢复示例", on_click=on_reset).props("outline dense color=grey-8 size=sm")
            ui.button("重新计算", on_click=on_recalculate).props("dense color=red-8 size=sm")
```

新增单组渲染 `_render_input_group`。参考现有 `_render_form_panel` 的字段渲染方式,只渲染 `group_key` 对应的一组字段。**实现前先阅读** `app.py` 中现有的 `_render_form_panel` 与 `_render_dual_extras_form_group`(约 819 行起),复用其字段控件构造逻辑,按 `group_key` 过滤:
```python
def _render_input_group(
    ui: Any,
    state: WorkbenchState,
    group_key: str,
    on_recalculate: Callable[[], None],
    on_select_group: Callable[[str], None],
) -> None:
    """只渲染单个表单组的输入字段(选中块所属组)。

    复用既有字段渲染:遍历 state.form_data 中该组字段,
    用与 _render_form_panel 相同的输入控件构造,on_change 触发 on_recalculate。
    """
    label_map = {
        "worm_mesh": "蜗杆蜗轮副", "helical_mesh": "斜齿轮齿条啮合",
        "worm_support": "蜗杆轴支承", "wheel_support": "助力小齿轮轴支承",
        "dual_extras.input_pinion_support": "输入小齿轮轴支承",
        "dual_extras.rack": "齿条", "dual_extras.driver_input_torque_Nm": "输入驱动",
    }
    ui.html(f'<div class="inp-title">{label_map.get(group_key, group_key)}</div>'
            f'<div class="inp-sub">输入参数 · 可编辑</div>')
    _render_form_fields_for_group(ui, state, group_key, on_recalculate, on_select_group)
```

> `_render_form_fields_for_group` 为对现有 `_render_form_panel`/`_render_dual_extras_form_group` 的最小抽取:把"按 group_key 渲染该组字段控件"的分支提取为可复用函数,输入/斜齿/支承组走 `state.form_data[...]`,dual_extras 组走 `state.form_data["dual_extras"]`。实现时保持原有控件 props 与 on_change 接线不变,仅按 group_key 选择渲染哪一组。

- [ ] **Step 4: 加左栏输入区 CSS**

```css
.col-left-input { border-top: 1px solid #d0ccc6; margin-top: 12px; background: #fbfaf9; padding-bottom: 8px; }
.inp-title { padding: 8px 12px 4px; font-weight: 700; font-size: 12px; color: #cc0000; }
.inp-sub { padding: 0 12px 8px; font-size: 10px; color: #aaa; letter-spacing: 1px; }
.col-left-actions { display: flex; gap: 8px; padding: 10px 12px; }
```

- [ ] **Step 5: 运行验证通过 + 回归**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/ -v`
Expected: PASS(选中块过滤新用例通过;既有 form 相关用例若断言全量表单存在需相应更新)

- [ ] **Step 6: 手动 smoke(强制)**

启动 app:① 左栏默认只有树 + 操作按钮,无一长条全量表单;② 点拓扑"蜗杆轴"→ 左栏树高亮该项且下方出现"蜗杆轴支承"输入组;③ 改一个数值→"重新计算"→右栏/拓扑数值更新;④ 点"« 折叠"→左栏收成竖 rail,点 rail 展开。

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_logic.py
git commit -m "feat: left column shows tree plus selected-block inputs only"
```

---

## Task 7: 右栏改只读标签页(输出/公式/校核)

右栏去掉"输入参数"段,把"输出/公式/校核"三段改为标签页(默认输出),标签切换走 Task 2 的客户端 JS(`data-rt-tab`/`data-rt-panel`)。关键量头条保留在标签之上。

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`_render_detail_column`、`_render_detail_content_sections`)
- Test: `tests/ui/test_app_smoke.py` + 手动 smoke

**Interfaces:**
- Consumes: `DetailModel.content`(既有:`input_html/trace_html/output_html/checks_html`)、`DetailModel.key_metrics`、`DetailModel.output_rows`
- Produces: 右栏 DOM 含 `.rt-tabs` 三个 `[data-rt-tab=out|fml|chk]`,及三个 `[data-rt-panel=...]`;**不含**输入参数段。

- [ ] **Step 1: 写失败测试**

```python
def test_detail_column_uses_tabs_without_input_section():
    import inspect
    src = inspect.getsource(app_module._render_detail_content_sections)
    assert 'data-rt-tab="out"' in src
    assert 'data-rt-tab="fml"' in src
    assert 'data-rt-tab="chk"' in src
    # 右栏不再渲染"输入参数"段
    assert "输入参数" not in src
    assert "input_html" not in src
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py::test_detail_column_uses_tabs_without_input_section -v`
Expected: FAIL

- [ ] **Step 3: 实现**

把 `_render_detail_content_sections` 改为标签页布局(去掉输入段):
```python
def _render_detail_content_sections(
    ui: Any,
    detail_model: DetailModel,
    on_pin: Callable[[WatchItem], None],
) -> None:
    """右栏只读标签页:输出(默认)/公式代入/校核。"""
    assert detail_model.content is not None
    ui.html(
        '<div class="rt-tabs">'
        '<div data-rt-tab="out" class="rt-tab active">输出</div>'
        '<div data-rt-tab="fml" class="rt-tab">公式代入</div>'
        '<div data-rt-tab="chk" class="rt-tab">校核</div>'
        '</div>'
    )
    # 输出面板:用原生按钮渲染,确保 Pin 接线
    with ui.element("div").classes("rt-panel active").props('data-rt-panel=out'):
        if detail_model.output_rows:
            _render_detail_output_rows(ui, detail_model.output_rows, on_pin)
        else:
            ui.html(detail_model.content.output_html)
    with ui.element("div").classes("rt-panel").props('data-rt-panel=fml'):
        ui.html(detail_model.content.trace_html)
    with ui.element("div").classes("rt-panel").props('data-rt-panel=chk'):
        ui.html(detail_model.content.checks_html)
```

> 注:NiceGUI `.props('data-rt-panel=out')` 会把该属性写到元素上,供 JS 选择;若某版本 props 不接受裸属性,改用 `ui.html` 包裹整段面板 div。实现时先跑 smoke 确认属性确实出现在 DOM。

`_render_detail_column` 中保持关键量头条与 `source_note` 不变,仅内容段改为上面的标签实现;并把列 class 由 `detail-card` 调整为 `workbench-column col-right`(与 Task 1 CSS 对齐):
```python
    with ui.element("div").classes("workbench-column col-right"):
```

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py -v`
Expected: PASS

- [ ] **Step 5: 手动 smoke(强制)**

启动 app,选中一个块:① 右栏顶部关键量大数在;② 三标签"输出/公式/校核"可点切换,默认显示输出;③ 输出行 Pin 可点并出现在底部 dock 的 Watch;④ 右栏不再出现"输入参数"段。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_smoke.py
git commit -m "feat: right column read-only tabs for output/trace/checks"
```

---

## Task 8: Watch 从右栏迁入 dock 收口

移除右栏内 `_render_watch_panel` 调用(Task 3 已在 dock 渲染 Watch),消除过渡期重复。

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`_render_detail_column` 末尾)
- Test: `tests/ui/test_app_smoke.py`

**Interfaces:**
- Consumes: dock 的 Watch 渲染(Task 3)
- Produces: `_render_detail_column` 不再调用 `_render_watch_panel`。

- [ ] **Step 1: 写失败测试**

```python
def test_detail_column_no_longer_renders_watch_panel():
    import inspect
    src = inspect.getsource(app_module._render_detail_column)
    assert "_render_watch_panel" not in src
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py::test_detail_column_no_longer_renders_watch_panel -v`
Expected: FAIL

- [ ] **Step 3: 实现**

删除 `_render_detail_column` 末尾的 `_render_watch_panel(ui, state.watch_state, on_unpin)` 一行。`_render_watch_panel` 函数本身保留(dock 用的是 `render_watch_panel_html`,两者独立;若确认 `_render_watch_panel` 再无调用者,可一并删除并从相关测试移除引用)。

因 dock 的 unpin 需要接线:`render_watch_panel_html` 生成的 `✕` 按钮带 `data-unpin` 属性,但当前 dock 用纯 `ui.html` 无法回调。**本任务同时**在 `_render_dock` 里为 dock 的 Watch 面板补 unpin 桥接:
```python
def _render_dock(ui: Any, state: WorkbenchState, on_unpin: Callable[[str], None]) -> None:
    """底部 dock:Watch(带 unpin 桥接)+ Sweep/导出占位。"""
    from epsloadpath.ui.watch_panel import render_watch_panel_html
    watch_html = render_watch_panel_html(state.watch_state)
    shell = build_dock_shell_html(
        active_tab="watch",
        watch_html=watch_html,
        sweep_html='<div class="dock-placeholder">Sweep 待接线</div>',
        export_html='<div class="dock-placeholder">导出 待接线</div>',
    )
    with ui.element("div").classes("wb-dock"):
        dock_el = ui.html(shell)
        # unpin 桥接:点 ✕(data-unpin) → 事件回服务端
        bridge = ui.element("div").style("display:none")
        bridge.on("unpin_event", lambda e: on_unpin(e.args), ["detail"])
        ui.run_javascript(_dock_unpin_bind_js(bridge.id))


def _dock_unpin_bind_js(bridge_id: str) -> str:
    """dock Watch 面板的 ✕ 按钮 → emit unpin 事件到服务端桥。"""
    return (
        "(function(){var b=getElement(%s);"
        "document.addEventListener('click',function(e){"
        "var t=e.target.closest('[data-unpin]');"
        "if(t){b.$emit('unpin_event', t.getAttribute('data-unpin'));}"
        "});})();" % bridge_id
    )
```

> 参考既有 `get_topology_bind_js`/`parse_topology_event_args` 的桥接写法(`topology.py` / `app.py`),`getElement`/`$emit` 为 NiceGUI 既有全局。实现时对齐既有桥接的实际 API 名称。

- [ ] **Step 4: 运行验证通过 + 回归**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/ -v`
Expected: PASS(既有 watch 相关用例若断言右栏含 watch 需更新为 dock)

- [ ] **Step 5: 手动 smoke(强制)**

启动 app:① Watch 只在底部 dock 出现,右栏不再有;② Pin 一个输出 → dock Watch 出现该项;③ 点该项 ✕ → 移除并右栏/ dock 同步刷新。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_smoke.py
git commit -m "refactor: move watch panel from right column into dock"
```

---

## Task 9: `build_shaft_layout` 数据映射(纯函数,强 TDD)

由输入 schema 构造 `ShaftLayout`,喂给既有 `render_shaft_svg`。仅支持 `worm_shaft`/`wheel_shaft`(有完整两支承 + 啮合位置)与 `input_pinion_shaft`(仅两支承,无啮合 x);其余块返回 None。

**Files:**
- Create: `src/epsloadpath/ui/shaft_layout_map.py`
- Create: `tests/ui/test_shaft_layout_map.py`

**Interfaces:**
- Consumes: `Stage1Input`(`worm_support`/`wheel_support`: `TwoBearingSupportConfig{left_bearing.position_x_mm, right_bearing.position_x_mm, arrangement}`;`worm_mesh.worm_mesh_position_x_mm`/`wheel_mesh_position_x_mm`)、`DualPinionExtras.input_pinion_support`、`SupportArrangement.locating_is_left`(property,`True`=左端为固定/定位端)、`ShaftLayout`/`ShaftPoint`/`PointType`。
- Produces: `build_shaft_layout(block_id, stage1, extras) -> ShaftLayout | None`。

- [ ] **Step 1: 写失败测试**

```python
from epsloadpath.ui.shaft_layout_map import build_shaft_layout
from epsloadpath.ui.presets import build_default_stage1_input, build_default_dual_pinion_extras
from epsloadpath.schemas.shaft_geometry import PointType


def _defaults():
    return build_default_stage1_input(), build_default_dual_pinion_extras()


def test_non_shaft_block_returns_none():
    stage1, extras = _defaults()
    assert build_shaft_layout("worm_mesh", stage1, extras) is None
    assert build_shaft_layout("rack", stage1, extras) is None


def test_worm_shaft_layout_has_two_bearings_and_mesh():
    stage1, extras = _defaults()
    layout = build_shaft_layout("worm_shaft", stage1, extras)
    assert layout is not None
    types = sorted(p.point_type for p in layout.points)
    # 两个轴承(一固一浮)+ 一个啮合点
    assert PointType.MESH_LOAD in types
    bearing_types = [p.point_type for p in layout.points if p.point_type != PointType.MESH_LOAD]
    assert len(bearing_types) == 2
    assert PointType.BEARING_FIXED in bearing_types
    assert PointType.BEARING_FLOATING in bearing_types
    # 位置来自 support 配置
    xs = [p.position_x_mm for p in layout.points]
    assert stage1.worm_support.left_bearing.position_x_mm in xs
    assert stage1.worm_support.right_bearing.position_x_mm in xs
    assert stage1.worm_mesh.worm_mesh_position_x_mm in xs


def test_worm_shaft_arrangement_lr_left_is_fixed():
    stage1, extras = _defaults()
    from epsloadpath.schemas.inputs import SupportArrangement
    stage1.worm_support.arrangement = SupportArrangement.LOCATING_FLOATING_LR
    layout = build_shaft_layout("worm_shaft", stage1, extras)
    left_x = stage1.worm_support.left_bearing.position_x_mm
    left_pt = next(p for p in layout.points if p.position_x_mm == left_x and p.point_type != PointType.MESH_LOAD)
    assert left_pt.point_type == PointType.BEARING_FIXED


def test_input_pinion_shaft_has_bearings_only():
    stage1, extras = _defaults()
    layout = build_shaft_layout("input_pinion_shaft", stage1, extras)
    assert layout is not None
    assert all(p.point_type != PointType.MESH_LOAD for p in layout.points)
    assert len(layout.points) == 2
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_shaft_layout_map.py -v`
Expected: FAIL(模块不存在)

- [ ] **Step 3: 实现 `shaft_layout_map.py`**

```python
"""由输入 schema 构造轴布局几何(ShaftLayout),供 shaft_diagram 渲染。"""
from __future__ import annotations

from epsloadpath.schemas.dual_pinion import DualPinionExtras
from epsloadpath.schemas.inputs import Stage1Input, TwoBearingSupportConfig
from epsloadpath.schemas.shaft_geometry import PointType, ShaftLayout, ShaftPoint


def _bearing_points(support: TwoBearingSupportConfig) -> list[ShaftPoint]:
    """两支承点:按 arrangement 定固定/浮动端。locating_is_left=True 时左端固定。"""
    if support.arrangement.locating_is_left:
        left_type, right_type = PointType.BEARING_FIXED, PointType.BEARING_FLOATING
        left_label, right_label = "FIX", "FLT"
    else:
        left_type, right_type = PointType.BEARING_FLOATING, PointType.BEARING_FIXED
        left_label, right_label = "FLT", "FIX"
    return [
        ShaftPoint(label=left_label, position_x_mm=support.left_bearing.position_x_mm, point_type=left_type),
        ShaftPoint(label=right_label, position_x_mm=support.right_bearing.position_x_mm, point_type=right_type),
    ]


def build_shaft_layout(
    block_id: str,
    stage1: Stage1Input,
    extras: DualPinionExtras,
) -> ShaftLayout | None:
    """构造指定轴块的 ShaftLayout;非轴块返回 None。

    支持:
      - worm_shaft: 两支承(worm_support) + 蜗杆啮合点(worm_mesh_position_x_mm)
      - wheel_shaft: 两支承(wheel_support) + 蜗轮啮合点(wheel_mesh_position_x_mm)
      - input_pinion_shaft: 仅两支承(extras.input_pinion_support),暂无干净啮合 x
    """
    if block_id == "worm_shaft":
        points = _bearing_points(stage1.worm_support)
        points.append(ShaftPoint(
            label="WG", position_x_mm=stage1.worm_mesh.worm_mesh_position_x_mm,
            point_type=PointType.MESH_LOAD,
        ))
        return ShaftLayout(name="蜗杆轴 · 受力示意", points=points)
    if block_id == "wheel_shaft":
        points = _bearing_points(stage1.wheel_support)
        points.append(ShaftPoint(
            label="WG", position_x_mm=stage1.worm_mesh.wheel_mesh_position_x_mm,
            point_type=PointType.MESH_LOAD,
        ))
        return ShaftLayout(name="助力小齿轮轴 · 受力示意", points=points)
    if block_id == "input_pinion_shaft":
        return ShaftLayout(name="输入小齿轮轴 · 支承", points=_bearing_points(extras.input_pinion_support))
    return None
```

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_shaft_layout_map.py -v`
Expected: PASS(5 条)

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/shaft_layout_map.py tests/ui/test_shaft_layout_map.py
git commit -m "feat: map input schema to shaft layout geometry"
```

---

## Task 10: 中栏内嵌选中轴受力图

选中轴块时,在中栏拓扑下方渲染 `render_shaft_svg(build_shaft_layout(...))`;非轴块不渲染。

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`_render_topology_column`)
- Test: `tests/ui/test_app_smoke.py` + 手动 smoke

**Interfaces:**
- Consumes: `build_shaft_layout`(Task 9)、`render_shaft_svg`(既有 `shaft_diagram`)、`state.input_data`(Stage1Input)、`state.extras`(DualPinionExtras)、`state.selection.selected_block_id`
- Produces: 选中 `worm_shaft`/`wheel_shaft`/`input_pinion_shaft` 时中栏含 `<svg`;非轴块不含轴图容器。

- [ ] **Step 1: 写失败测试**

```python
def test_topology_column_embeds_shaft_svg_for_shaft_block():
    import inspect
    src = inspect.getsource(app_module._render_topology_column)
    assert "build_shaft_layout" in src
    assert "render_shaft_svg" in src
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py::test_topology_column_embeds_shaft_svg_for_shaft_block -v`
Expected: FAIL

- [ ] **Step 3: 实现**

`app.py` import 追加:
```python
from epsloadpath.ui.shaft_diagram import render_shaft_svg
from epsloadpath.ui.shaft_layout_map import build_shaft_layout
```

在 `_render_topology_column` 的画布区(拓扑 `ui.html(...)` 之后、bridge 之前)插入:
```python
            selected = state.selection.selected_block_id
            if selected is not None:
                layout = build_shaft_layout(selected, state.input_data, state.extras)
                if layout is not None:
                    svg = render_shaft_svg(layout)
                    ui.html(
                        f'<div class="shaftbox"><div class="shaftbox-h">▸ {layout.name}</div>{svg}</div>'
                    )
```

加 CSS:
```css
.shaftbox { margin-top: 20px; border: 1px solid #d0ccc6; background: #fbfaf9; padding: 6px; max-width: 560px; }
.shaftbox-h { font-size: 10px; color: #aaa; letter-spacing: 1px; text-transform: uppercase; padding: 2px 4px 6px; }
```

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py -v`
Expected: PASS

- [ ] **Step 5: 手动 smoke(强制)**

启动 app:① 选中"蜗杆轴"/"助力小齿轮轴"→ 拓扑下方出现受力 SVG(FIX/FLT 轴承符号 + 啮合力箭头 + mm 位置);② 选中"蜗杆蜗轮副"/"齿条"/"电机"→ 不出现轴图;③ 缩放拓扑时轴图随画布一起缩放。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_smoke.py
git commit -m "feat: embed selected shaft force diagram in topology column"
```

---

## Task 11: dock「导出」标签接线

把 dock 导出面板从占位改为真实导出按钮:当前选中块 Markdown/JSON + Watch CSV。

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`_render_dock`)
- Test: `tests/ui/test_app_smoke.py` + 手动 smoke

**Interfaces:**
- Consumes: `export.export_block_markdown/export_block_json/export_watch_csv`(既有)、`state.dual_result`、`state.watch_state.current_values`、当前选中块的 `BlockResult` 与 `input_info`(参考 `build_drawer_content` 的取值方式)
- Produces: dock 导出面板含"导出 Markdown/CSV"按钮,点击触发 `ui.download`。

- [ ] **Step 1: 写失败测试**

```python
def test_dock_render_wires_export_buttons():
    import inspect
    src = inspect.getsource(app_module._render_dock)
    assert "export_block_markdown" in src or "export_watch_csv" in src
    assert "download" in src  # ui.download 接线
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py::test_dock_render_wires_export_buttons -v`
Expected: FAIL

- [ ] **Step 3: 实现**

`app.py` import 追加:
```python
from epsloadpath.ui.export import export_block_markdown, export_watch_csv
```

`_render_dock` 中,把导出占位改为真实面板。因 `build_dock_shell_html` 用纯 HTML 串,导出按钮需要 NiceGUI 回调,故导出面板改为:shell 里导出面板放空容器占位,渲染后用 NiceGUI 元素补按钮。最简做法:导出面板不走 shell 的 export_html,而在 dock 内单独渲染一段带原生按钮的容器,并用 CSS 让其归入 export 面板。实现如下(dock 内容改为混合:watch/sweep 走 HTML 串,export 走原生元素):
```python
def _render_dock(ui: Any, state: WorkbenchState, on_unpin: Callable[[str], None]) -> None:
    """底部 dock:Watch(HTML+桥接) / Sweep(占位) / 导出(原生按钮)。"""
    from epsloadpath.ui.watch_panel import render_watch_panel_html
    watch_html = render_watch_panel_html(state.watch_state)
    shell = build_dock_shell_html(
        active_tab="watch",
        watch_html=watch_html,
        sweep_html='<div class="dock-placeholder">Sweep 待接线</div>',
        export_html='',  # 导出面板用原生元素单独渲染
    )
    with ui.element("div").classes("wb-dock"):
        ui.html(shell)
        bridge = ui.element("div").style("display:none")
        bridge.on("unpin_event", lambda e: on_unpin(e.args), ["detail"])
        ui.run_javascript(_dock_unpin_bind_js(bridge.id))
        # 导出面板补原生按钮(选择器命中 shell 里的 export 面板容器)
        with ui.element("div").classes("dock-export-actions"):
            def _download_md() -> None:
                block_id, result, info = _current_block_export_payload(state)
                if result is not None:
                    ui.download(export_block_markdown(block_id, result, info).encode(), f"{block_id}.md")

            def _download_watch_csv() -> None:
                ui.download(export_watch_csv(state.watch_state.current_values).encode(), "watch.csv")

            ui.button("导出当前块 Markdown", on_click=_download_md).props("outline dense size=sm color=grey-8")
            ui.button("导出 Watch CSV", on_click=_download_watch_csv).props("outline dense size=sm color=grey-8")
```

新增取当前块导出载荷的辅助(参考 `build_dual_pinion_block_results` 与 `build_drawer_content` 的取值):
```python
def _current_block_export_payload(state: WorkbenchState):
    """返回 (block_id, BlockResult|None, input_info) 供导出。"""
    block_id = state.selection.selected_block_id or ""
    if state.dual_result is None or not block_id:
        return block_id, None, {}
    results = build_dual_pinion_block_results(state.dual_result)
    result = results.get(block_id)
    return block_id, result, {}
```

> `dock-export-actions` 用 CSS 归入 export 面板:因原生按钮在 shell 之后渲染,默认在 export 面板外。最简处理:CSS 让 `.dock-export-actions` 默认 `display:none`,仅当 export 标签 active 时显示。为此在 Task 2 的 dock 切换 JS 中,对 `data-dock-tab="export"` 额外切换 `.dock-export-actions` 的显隐;或更简单——把 `.dock-export-actions` 放进 `[data-dock-panel="export"]` 容器内渲染。**推荐后者**:先渲染 shell(export 面板为空容器),再用 `ui.run_javascript` 不可行(要原生按钮)。因此改用:导出面板始终可见于 dock 底部一行,不随标签切换(导出是全局动作),标签仅切 watch/sweep 内容区。实现时择一并在 smoke 验证按钮可点、可下载。

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py tests/ui/test_export.py -v`
Expected: PASS

- [ ] **Step 5: 手动 smoke(强制)**

启动 app:选中一个块 → dock"导出"→ 点"导出当前块 Markdown"下载到 `.md`;Pin 几个量 → "导出 Watch CSV"下载到 `.csv`。打开文件确认内容非空。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_smoke.py
git commit -m "feat: wire export buttons in dock"
```

---

## Task 12: dock「Sweep」标签接线

把 Sweep 占位改为:参数下拉 + 执行 + Plotly 响应曲线。

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`_render_dock` 的 sweep 面板)
- Test: `tests/ui/test_app_smoke.py` + 手动 smoke

**Interfaces:**
- Consumes: `sweep.build_sweep_param_options`/`render_sweep_chart_html`(既有 `ui/sweep.py`)、`assemblies/sweep.execute_sweep`/`SweepConfig`(既有)、`assemblies/graph.AssemblyGraph`(既有,从当前输入构图)
- Produces: dock sweep 面板含参数下拉(`ui.select`)、"执行扫描"按钮、图表容器;执行后 `render_sweep_chart_html` 注入容器。

- [ ] **Step 1: 写失败测试**

```python
def test_dock_render_wires_sweep():
    import inspect
    src = inspect.getsource(app_module._render_dock)
    assert "build_sweep_param_options" in src or "render_sweep_chart_html" in src
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py::test_dock_render_wires_sweep -v`
Expected: FAIL

- [ ] **Step 3: 实现**

**实现前先阅读** `tests/ui/test_sweep_ui.py` 与 `src/epsloadpath/assemblies/sweep.py`(`execute_sweep`/`SweepConfig` 签名)、`assemblies/graph.py`(如何从输入构 `AssemblyGraph`),按其真实签名接线。在 `_render_dock` 的 sweep 面板处(把上一任务里 `sweep_html` 占位替换为原生渲染区):
```python
from epsloadpath.ui.sweep import build_sweep_param_options, render_sweep_chart_html
# ... 在 dock 内、export 之外补 sweep 区(同样归入 [data-dock-panel="sweep"] 或独立区)
def _render_sweep_panel(ui: Any, state: WorkbenchState) -> None:
    """Sweep:选参数 + 执行 + 曲线。"""
    graph = _build_assembly_graph_from_state(state)  # 见下
    options = build_sweep_param_options(graph)
    labels = [o["label"] for o in options] or ["(无可扫描参数)"]
    sel = ui.select(labels, value=labels[0]).props("outlined dense")
    chart_box = ui.html('<div class="sweep-chart-empty">选参数后点执行</div>')

    def _run() -> None:
        chosen = next((o for o in options if o["label"] == sel.value), None)
        if chosen is None:
            return
        df = _execute_sweep_for(graph, chosen)  # 见下:调用 execute_sweep + SweepConfig
        chart_box.set_content(render_sweep_chart_html(df, chosen["param"]))

    ui.button("执行扫描", on_click=_run).props("dense size=sm color=red-8")
```

`_build_assembly_graph_from_state` 与 `_execute_sweep_for` 按 `assemblies/graph.py`/`assemblies/sweep.py` 的真实构图与执行 API 实现(阅读源码后填写精确调用;`SweepConfig` 需要 block_id/param/取值范围,范围可取当前值 ±50% 或固定 5 点)。若从当前 UI 状态构 `AssemblyGraph` 成本过高,可退一步:sweep 面板本任务只接"参数下拉 + 图表容器 + 执行按钮"骨架,执行逻辑复用 `test_sweep_ui.py` 已验证的最小路径;确实无法在本轮打通则在面板显示"敬请期待"并记入 Remaining Work,但**不得**留死按钮无反馈。

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py tests/ui/test_sweep_ui.py -v`
Expected: PASS

- [ ] **Step 5: 手动 smoke(强制)**

启动 app:dock"Sweep"→ 选一个参数 → "执行扫描"→ 出现 Plotly 曲线。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_smoke.py
git commit -m "feat: wire parameter sweep panel in dock"
```

---

## Task 13: 全量回归 + 窄屏兜底 + 收口

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`@media` 兜底)
- Test: 全量

**Interfaces:** 无新增

- [ ] **Step 1: 更新窄屏兜底 CSS**

把旧 `@media (max-width: 1100px)` 段更新为对 flex 三栏的兜底(窄屏纵向堆叠,dock 保留):
```css
@media (max-width: 1100px) {
  .workbench-cols { flex-direction: column; }
  .col-left, .col-right { width: 100% !important; }
  .col-mid { min-width: 0; }
  .wb-handle { display: none; }
}
```
删除旧段中已失效的 `.workbench-grid`/`.topology-stage` 规则(若 `.topology-stage` 仍被 topology.py 使用则保留)。**先** `grep -n "topology-stage\|workbench-grid" src/epsloadpath/ui/` 确认无残留引用再删。

- [ ] **Step 2: 全量回归**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ -q`
Expected: PASS(全绿)。如有既有用例因布局改名失败,逐一核对是"合理的契约更新"还是"真回归",前者更新断言、后者修实现。

- [ ] **Step 3: 全流程手动 smoke(强制)**

启动 app,逐项核对验收标准:全宽无留白 / 缩放平移 / 左栏折叠且只显选中块输入 / 拖拽栏宽受 min-max 约束 / 右栏三标签只读 / 轴图按块出现 / dock Watch·Sweep·导出可用可收起 / 1440px 与 1920px 下中栏随窗变宽。

- [ ] **Step 4: 写任务报告**

在 `docs/reports/2026-07-05-workbench-layout-redesign.md` 写 Summary/Scope/Architecture Decisions/Verification/Remaining Work。

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/app.py docs/reports/2026-07-05-workbench-layout-redesign.md
git commit -m "test: regression pass and narrow-screen fallback for new layout"
```

---

## Self-Review(作者自查)

- **Spec coverage**:全宽去 1260px(T1)、栏宽 min/max(T1)、dock(T2/T3)、拖拽+折叠+持久化(T2)、缩放平移(T2/T4)、左栏树+上下文输入(T5/T6)、右栏只读标签(T7)、Watch 迁 dock(T8)、轴图映射+内嵌(T9/T10)、导出接线(T11)、Sweep 接线(T12)、窄屏兜底+回归(T13)。spec §3–§7 均有对应 Task。
- **接入现状标注对齐**:T9/T10 明确轴图为"新增映射";T11/T12 明确导出/Sweep 为"有函数需接线";T8 为 Watch"已接入需迁移"——与 spec §4 状态标注一致。
- **Placeholder 扫描**:T6 的 `_render_form_fields_for_group`、T12 的 sweep 执行明确要求"实现前阅读既有源码再填精确调用",给出了退路与禁止项(不得留死按钮),非空泛占位。
- **类型一致**:`build_shaft_layout(block_id, stage1, extras)` 在 T9 定义、T10 消费一致;`build_dock_shell_html`/`get_workbench_layout_js` T2 定义、T3+ 消费一致;`visible_input_group_for_selection` T6 定义即用。
- **已知风险**:T6 的表单单组抽取、T12 的 sweep 构图依赖既有源码细节,列为实现时必读项;二者均给出"最小可行 + 记入 Remaining Work"的安全退路。
