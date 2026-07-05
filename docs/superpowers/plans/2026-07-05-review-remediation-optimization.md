# Review Remediation Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
> 输入审查: Claude 三线 review 反馈，当前分支 `codex/coupling-body-phase-a`。

**Goal:** 修复 review 确认的载荷符号、三栏可用性、Pin 接线、零扭矩、详情索引、状态隔离和打包数据问题，让计算链与三栏工作台同时达到可复核和可用状态。

**Architecture:** 先修计算真相源，再修 UI 表达层。载荷符号在模块输出处一次性纠正，由现有 shaft/rack 平衡求解器自然重算反力；三栏 UI 继续使用 `DualPinionInput -> DualPinionResult -> DetailModel` 单一数据流，不恢复旧 popup/drawer 路径。

**Tech Stack:** Python 3.12, pydantic v2, NiceGUI, pytest, Playwright/browser smoke verification.

---

## Current Verdict

- P0 `helical_rack` 与蜗杆侧 `moment_y_Nmm` 符号问题: **成立**。当前 helical 与 worm side 都出现 `force_z_N * moment_y_Nmm > 0`，wheel side 为负；反力方向和幅值会随修正变化。
- P1 拓扑初始半幅可见: **成立**。`render_topology_html` 固定 `_WIDTH = 960`，容器只有 `overflow-x: auto`，在当前三栏中间列无法首屏完整看到助力路径。
- P1 中栏选中未反向高亮左栏: **成立**。`_linked_block_ids_for_state` 只把同组 block 传给 topology，不向 input column 传 selected/linked class。
- P2 输出结果区 Pin 死接线: **成立**。`DetailModel.output_rows` 已生成，但 `_render_detail_content_sections` 仍渲染旧 `content.output_html`，没有消费 native rows。
- P2 输入轴承不可点: **成立**。`input_brg_upper/lower` 在 `topology.py` 渲染时没有 `block_id`，虽然 `SELECTABLE_BLOCKS` 和 detail model 已支持。
- P2 `loads[2]/loads[8]`: **成立**。`_build_block_input_info_from_graph` 用 graph 全局 `conn_index` 作为 merge list 下标。
- P2 蜗杆零扭矩拒绝: **成立**。`calculate_worm_gear_mesh` 对 `torque_input_Nm <= 0` 抛 `UnsupportedConfigurationError`。
- P2 NU205 纯轴向误报无载: **成立**。`P0_N=0` 时同时给出轴向超范围和无载/无穷大。
- P3 全进程共享状态: **成立**。`main()` 外层 `state_holder = {"state": build_initial_state()}` 被所有 `@ui.page("/")` 客户端闭包共享。
- P3 package data: **成立**。`pyproject.toml` 未声明 `src/epsloadpath/data/**/*.json`。
- P3 死代码和报告补账: **部分成立**。`block_popup.py`、`build_topology_block_values`、旧 drawer HTML 等仍存在；是否删除需在 P0-P2 绿灯后单独收束。

## Global Constraints

- 所有对话、注释、docstring、报告使用中文；commit message 使用英文。
- 不提交未跟踪本机噪音: `.DS_Store`、`.venv/`、未确认的 `AGENTS.md`、`docs/superpowers/prototypes/`。
- 每个任务先写能失败的测试，再改生产代码。
- 物理修正允许更新既有反力基线；更新时要说明是物理定义变化，不是零漂移回归。
- 常用测试命令:

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/modules/ tests/assemblies/ -q
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ui/ -q
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ -q
```

---

## Task 1: P0 Correct Gear Mesh Moment Sign

**Files:**
- Modify: `src/epsloadpath/modules/helical_rack.py`
- Modify: `src/epsloadpath/modules/worm_gear.py`
- Modify: `tests/modules/test_helical_rack.py`
- Modify: `tests/modules/test_worm_gear.py`
- Modify if baseline assertions fail: `tests/assemblies/test_stage1_assembly.py`, `tests/assemblies/test_dual_pinion_assembly.py`, UI detail baseline tests.

- [ ] **Step 1: Add failing helical sign tests**

Append tests requiring radial force and added bending moment to have opposite signs for nonzero separated contact:

```python
def test_added_moment_opposes_radial_contact_direction_for_positive_torque():
    result = calculate_helical_pinion_rack_mesh(
        HelicalPinionRackInput(
            torque_input_Nm=10.0,
            pinion_pitch_diameter_mm=50.0,
            helix_angle_deg=20.0,
            transverse_pressure_angle_deg=25.0,
            mesh_efficiency=0.9,
            mesh_position_x_mm=90.0,
            rack_mesh_position_u_mm=120.0,
        )
    )

    assert result.shaft_load.force_z_N > 0
    assert result.shaft_load.moment_y_Nmm < 0
    assert result.shaft_load.force_z_N * result.shaft_load.moment_y_Nmm < 0
```

- [ ] **Step 2: Add failing worm sign test**

Add to `tests/modules/test_worm_gear.py`:

```python
def test_worm_side_added_moment_opposes_radial_contact_direction():
    result = calculate_worm_gear_mesh(_worm_input(10.0))

    assert result.worm_load.force_z_N > 0
    assert result.worm_load.moment_y_Nmm < 0
    assert result.worm_load.force_z_N * result.worm_load.moment_y_Nmm < 0
    assert result.wheel_load.force_z_N * result.wheel_load.moment_y_Nmm < 0
```

- [ ] **Step 3: Verify red**

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest \
  tests/modules/test_helical_rack.py::test_added_moment_opposes_radial_contact_direction_for_positive_torque \
  tests/modules/test_worm_gear.py::test_worm_side_added_moment_opposes_radial_contact_direction -q
```

Expected: FAIL because current `moment_y_Nmm` is positive on helical and worm side.

- [ ] **Step 4: Implement sign correction**

In `src/epsloadpath/modules/helical_rack.py`, replace direct `Fa*r` moment with a contact lever arm sign. The positive radial separation side uses a negative z lever arm; for the current Stage1 and dual-pinion positive torque paths this makes `My` oppose `Fz`.

```python
    contact_lever_z_mm = -r_mm
    moment_y_Nmm = axial_force_N * contact_lever_z_mm
```

In `src/epsloadpath/modules/worm_gear.py`, change only the worm-side moment:

```python
    worm_contact_lever_z_mm = -r1_mm
    wheel_contact_lever_z_mm = r2_mm
    worm_moment_y_Nmm = Fa1 * worm_contact_lever_z_mm
    wheel_moment_y_Nmm = Fa2 * wheel_contact_lever_z_mm
```

Update trace expressions to expose the lever arm sign:

```python
TraceStep(name="My_附加弯矩", expression="Fa·(-r)", value=moment_y_Nmm)
TraceStep(name="My_worm_附加弯矩", expression="Fa1·(-r₁)", value=worm_moment_y_Nmm)
TraceStep(name="My_wheel_附加弯矩", expression="Fa2·r₂", value=wheel_moment_y_Nmm)
```

- [ ] **Step 5: Update physical baselines**

Run module and assembly tests. Any failed bearing reaction baseline must be updated only after verifying all residual checks remain near zero:

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/modules/test_helical_rack.py tests/modules/test_worm_gear.py -q
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/assemblies/test_stage1_assembly.py tests/assemblies/test_dual_pinion_assembly.py -q
```

Expected: module tests PASS; assembly residuals PASS after any intentional reaction baseline updates.

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/modules/helical_rack.py src/epsloadpath/modules/worm_gear.py \
  tests/modules/test_helical_rack.py tests/modules/test_worm_gear.py tests/assemblies/test_stage1_assembly.py \
  tests/assemblies/test_dual_pinion_assembly.py
git commit -m "fix: correct gear mesh moment sign convention"
```

## Task 2: P1 Make Topology Fit And Reflect Selection Back To Input

**Files:**
- Modify: `src/epsloadpath/ui/app.py`
- Modify: `src/epsloadpath/ui/topology.py`
- Modify: `tests/ui/test_app_logic.py`
- Modify: `tests/ui/test_topology.py`

- [ ] **Step 1: Add red tests for responsive fit contract**

Add a topology HTML test that requires an explicit scale-ready wrapper or CSS variable instead of only fixed 960px width:

```python
def test_topology_html_exposes_fixed_geometry_for_scaled_container():
    html = render_topology_html({})

    assert "width:960px" in html
    assert "transform-origin:top left" in html
```

Add an app CSS test that requires `.topology-container` to hide overflow after scale, not show a horizontal scrollbar as the primary solution.

- [ ] **Step 2: Verify red**

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_topology.py -k scaled_container -q
```

Expected: FAIL because current topology HTML has fixed width but no scale contract.

- [ ] **Step 3: Implement fit wrapper**

Keep `_WIDTH = 960` and `_HEIGHT = 800` as drawing coordinates, but make the rendered root transformable:

```python
f'<div class="topology-canvas" style="position:relative;width:{_WIDTH}px;height:{_HEIGHT}px;'
f'background:{_BG};margin:0;overflow:hidden;transform-origin:top left;">'
```

In `APP_CSS`, make `.topology-container` a clipping viewport with computed scale:

```css
.topology-container {
  position: relative;
  background: #f2f0ed;
  border: 1px solid #d0ccc6;
  padding: 16px;
  overflow: hidden;
}
.topology-container .topology-canvas {
  transform: scale(var(--topology-scale, 1));
}
```

Add JS after render to calculate `--topology-scale = min(1, availableWidth / 960)` and set container min-height to `800 * scale + padding`.

- [ ] **Step 4: Add selected group class helpers**

Create a pure helper in `app.py`:

```python
def form_group_state_class(state: WorkbenchState, group_key: str) -> str:
    linked = set(_linked_block_ids_for_state(state))
    selected = state.selection.selected_block_id
    group_blocks = set(blocks_for_form_group(group_key))
    if selected is not None and selected in group_blocks:
        return "form-group-selected"
    if linked.intersection(group_blocks):
        return "form-group-linked"
    return ""
```

Tests should select `wheel_shaft` and expect `wheel_support` to be selected.

- [ ] **Step 5: Render form group classes**

Thread the class into `_render_mesh_form_group`, `_render_support_form_group`, and `_render_dual_extras_form_group` so left column visually reflects topology selections and linked groups.

- [ ] **Step 6: Verify**

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_topology.py tests/ui/test_app_logic.py -q
```

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/app.py src/epsloadpath/ui/topology.py tests/ui/test_app_logic.py tests/ui/test_topology.py
git commit -m "fix: keep topology visible and reflect selection in input panel"
```

## Task 3: P2 Restore Detail Pin And Bearing Click Coverage

**Files:**
- Modify: `src/epsloadpath/ui/app.py`
- Modify: `src/epsloadpath/ui/topology.py`
- Modify: `tests/ui/test_app_logic.py`
- Modify: `tests/ui/test_topology.py`

- [ ] **Step 1: Add red test for native output rows**

Test a detail model with `output_rows` and assert `_render_detail_content_sections` or a new pure renderer uses those rows rather than `content.output_html`.

```python
def test_detail_output_rows_are_rendered_with_native_pin_buttons(minimal_dual_pinion_input):
    result = build_dual_pinion_result(minimal_dual_pinion_input)
    detail = build_dual_detail_model("wheel_shaft", minimal_dual_pinion_input, result)

    assert detail is not None
    assert detail.output_rows
    assert any(row.watch_item for row in detail.output_rows)
```

Then add app-level renderer coverage for the row labels and button callbacks if current tests allow injecting fake `ui`.

- [ ] **Step 2: Add red topology bearing test**

Require input bearings to carry real block ids:

```python
def test_topology_input_bearings_are_clickable_reaction_nodes():
    html = render_topology_html({})

    assert 'data-block="input_brg_upper"' in html
    assert 'data-block="input_brg_lower"' in html
```

- [ ] **Step 3: Verify red**

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_topology.py -k input_bearings -q
```

- [ ] **Step 4: Implement output-row rendering**

In `_render_detail_content_sections`, replace the output section with native rows:

```python
if title == "输出结果" and detail_model.output_rows:
    _render_detail_output_rows(ui, detail_model.output_rows, on_pin)
else:
    ui.html(html)
```

Add helper:

```python
def _render_detail_output_rows(ui: Any, rows: list[DrawerOutputRow], on_pin: Callable[[WatchItem], None]) -> None:
    for row in rows:
        with ui.element("div").classes("popup-row"):
            ui.html(f'<div class="popup-label">{row.label}</div>')
            ui.html(f'<div class="popup-value">{row.value_text}</div>')
            if row.watch_item is not None:
                ui.button("Pin", on_click=lambda _event, item=row.watch_item: on_pin(item)).props(
                    "outline dense size=sm color=red-8"
                )
```

Thread `on_pin` into `_render_detail_content_sections`.

- [ ] **Step 5: Make input bearings clickable**

In `topology.py`, pass block ids to input bearing render calls:

```python
block_id="input_brg_upper"
block_id="input_brg_lower"
```

- [ ] **Step 6: Verify**

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_topology.py tests/ui/test_topology_interaction.py tests/ui/test_app_logic.py -q
```

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/app.py src/epsloadpath/ui/topology.py tests/ui/test_app_logic.py tests/ui/test_topology.py
git commit -m "fix: wire detail output pins and input bearing nodes"
```

## Task 4: P2 Fix Error Visibility, Zero Torque, Load Indexing, And NU205 Pure Axial Label

**Files:**
- Modify: `src/epsloadpath/ui/app.py`
- Modify: `src/epsloadpath/modules/worm_gear.py`
- Modify: `src/epsloadpath/modules/bearing.py`
- Modify: `src/epsloadpath/ui/topology_interaction.py`
- Modify: relevant tests under `tests/modules/`, `tests/ui/`, `tests/assemblies/`.

- [ ] **Step 1: Add red tests**

Add tests for:
- `calculate_worm_gear_mesh(_worm_input(0.0))` returns zero forces/torque.
- `BearingBlock` with NU205 pure axial reaction does not set `load_case == "无载"`.
- Detail input keys for rack use `loads[0]` and `loads[1]`, not graph-global `loads[2]` / `loads[8]`.
- Failed recalc exposes error before or in hero/status area and marks old result as stale.

- [ ] **Step 2: Verify red**

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest \
  tests/modules/test_worm_gear.py::test_zero_torque_returns_zero_loads \
  tests/modules/test_bearing.py::test_roller_pure_axial_is_out_of_scope_not_zero_load \
  tests/ui/test_topology_interaction.py::test_detail_input_load_indices_are_port_local -q
```

- [ ] **Step 3: Allow worm zero torque**

Change guard to reject only negative torque:

```python
if input_data.torque_input_Nm < 0.0:
    raise UnsupportedConfigurationError(...)
```

Update module docstring and assumptions to say zero torque is treated as no-drive static point; negative torque remains unsupported as reverse drive/backdrive.

- [ ] **Step 4: Fix NU205 pure axial load classification**

In `bearing.py`, treat `axial_force_N > 0` as load present even when the chosen model has `Y0 = 0` and `Y = 0`:

```python
has_applied_load = radial_force_N > 0.0 or axial_force_N > 0.0
if not has_applied_load:
    checks["load_case"] = "无载"
    warnings.append("零载荷工况，静安全和寿命按无穷大处理")
elif P0_N <= 0.0 and not bearing_data.axial_capable:
    checks["load_case"] = "轴向载荷超适用范围"
```

- [ ] **Step 5: Make merge indices port-local**

In `_build_block_input_info_from_graph`, replace `conn_index` with a per-port counter:

```python
            merge_index = sum(
                1 for prev in graph._connections[:conn_index]
                if prev.to_block == block_id and prev.to_port == port.name
            )
            field_prefix = port.name if not conn.merge_as_list else f"{port.name}[{merge_index}]"
```

- [ ] **Step 6: Move error banner to visible status**

Render `state.error_message` directly below the hero/status row or at top of the three-column grid; add stale-result copy when old result is preserved.

- [ ] **Step 7: Verify**

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/modules/test_worm_gear.py tests/modules/test_bearing.py tests/ui/test_topology_interaction.py tests/ui/test_app_logic.py -q
```

- [ ] **Step 8: Commit**

```bash
git add src/epsloadpath/modules/worm_gear.py src/epsloadpath/modules/bearing.py \
  src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/app.py \
  tests/modules/test_worm_gear.py tests/modules/test_bearing.py tests/ui/test_topology_interaction.py tests/ui/test_app_logic.py
git commit -m "fix: clarify zero-load and detail input edge cases"
```

## Task 5: P3 Isolate Client State And Include Package Data

**Files:**
- Modify: `src/epsloadpath/ui/app.py`
- Modify: `pyproject.toml`
- Modify: `tests/ui/test_app_logic.py`
- Modify: `tests/ui/test_packaging_runtime.py`

- [ ] **Step 1: Add red tests**

Test state factory creates independent state holders per page/client helper. Test built wheel or package metadata includes `epsloadpath/data/bearings/6205.json` and `NU205.json`.

- [ ] **Step 2: Verify red**

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_logic.py tests/ui/test_packaging_runtime.py -q
```

- [ ] **Step 3: Introduce per-client state holder**

Move `state_holder = {"state": build_initial_state()}` into `page()` or a helper that NiceGUI creates per client, and pass it into a nested refreshable render. Keep pure functions unchanged.

- [ ] **Step 4: Include bearing JSON package data**

In `pyproject.toml`:

```toml
[tool.setuptools.package-data]
epsloadpath = ["data/**/*.json"]
```

- [ ] **Step 5: Verify**

```bash
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_logic.py tests/ui/test_packaging_runtime.py -q
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ -q
```

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py pyproject.toml tests/ui/test_app_logic.py tests/ui/test_packaging_runtime.py
git commit -m "fix: isolate workbench state and include bearing data"
```

## Task 6: P3 Clean Dead Paths And Write Closure Report

**Files:**
- Delete or modify after grep proof: `src/epsloadpath/ui/block_popup.py`, `tests/ui/test_block_popup.py`
- Modify: `src/epsloadpath/ui/topology_interaction.py`
- Modify: `docs/reports/2026-07-05-review-remediation-optimization.md`

- [ ] **Step 1: Grep dead paths**

```bash
rg -n "block_popup|build_topology_block_values|output_html|topology-popup|Stage1Result" src tests docs
```

Classify each hit as active, compatibility, or removable.

- [ ] **Step 2: Remove only proven-dead code**

Delete popup-only modules/tests if no active import remains. Keep `Stage1Result` only where current app compatibility still needs it.

- [ ] **Step 3: Write task report**

Create `docs/reports/2026-07-05-review-remediation-optimization.md` with Summary, Scope, Architecture Decisions, Verification, Remaining Work.

- [ ] **Step 4: Final verification**

```bash
git diff --check
TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ -q
```

Run browser smoke with the local NiceGUI app and capture at least desktop screenshot evidence for:
- full topology visible without horizontal scroll,
- topology block -> left group highlight,
- output-row Pin adds watch item,
- input bearing nodes open reaction detail,
- error banner visible near top.

- [ ] **Step 5: Commit**

```bash
git add -A src/epsloadpath/ui tests/ui docs/reports/2026-07-05-review-remediation-optimization.md
git commit -m "refactor: remove obsolete topology detail paths"
```

## Final Acceptance

- `git status --short --branch` shows only intentional tracked changes before each commit and no staged local noise.
- `git diff --check` passes.
- `TMPDIR=/tmp PYTHONPATH=src .venv/bin/python -m pytest tests/ -q` passes.
- Browser smoke confirms UI fixes that unit tests cannot prove.
- Final report states which Claude findings were fixed, deferred, or rejected.
