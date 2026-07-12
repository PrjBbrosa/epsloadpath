"""Stage1 NiceGUI 工作台。"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
from html import escape
import logging
import os
import tempfile
from typing import Any, Callable, Sequence
from uuid import uuid4

from pydantic import ValidationError

from epsloadpath.assemblies.dual_pinion_graph import _build_dual_pinion_graph_structure, _set_static_inputs
from epsloadpath.assemblies.sweep import SweepConfig, WatchItem, execute_sweep
from epsloadpath.core.block import BlockResult
from epsloadpath.schemas.dual_pinion import DualPinionExtras, DualPinionInput, DualPinionResult
from epsloadpath.schemas.inputs import (
    Stage1Input,
    SupportArrangement,
)
from epsloadpath.ui.block_form_map import blocks_for_form_group, form_group_for_block
from epsloadpath.ui.case_store import CompareState, delete_case, save_case
from epsloadpath.ui.export import export_block_json, export_block_markdown, export_watch_csv
from epsloadpath.ui.module_tree import build_module_tree_html
from epsloadpath.ui.model_file import ModelFileError, dump_model, load_model
from epsloadpath.ui.presets import build_default_dual_pinion_extras, build_default_stage1_input
from epsloadpath.ui.shaft_diagram import render_shaft_svg
from epsloadpath.ui.shaft_layout_map import build_shaft_layout
from epsloadpath.ui.sweep import (
    SweepRun,
    build_sweep_param_options,
    render_sweep_runs_chart_html,
    sweep_runs_to_csv,
)
from epsloadpath.ui.topology import build_probe_labels_html, render_topology_html, get_topology_bind_js
from epsloadpath.ui.topology_model import get_dual_pinion_scene
from epsloadpath.ui.topology_svg_export import export_topology_svg
from epsloadpath.ui.topology_interaction import (
    BEARING_WATCH_MAP,
    BLOCK_TITLES,
    DetailModel,
    SELECTABLE_BLOCKS,
    DrawerOutputRow,
    SummaryEntry,
    TopologySelectionState,
    SHAFT_DETAIL_BLOCKS,
    _build_block_input_info_from_graph,
    build_bearing_fix_flags,
    build_palette_entries,
    build_block_warning_flags,
    build_compare_block_values,
    build_diagnostics_model,
    build_dual_detail_model,
    build_dual_pinion_block_results,
    build_dual_pinion_input,
    build_dual_pinion_result,
    build_dual_pinion_static_inputs,
    build_dual_topology_block_values,
    build_summary_model,
    reduce_selection,
)
from epsloadpath.ui.watch_panel import WatchPanelState, format_watch_value
from epsloadpath.ui.workbench_layout import (
    build_zoom_toolbar_html,
    get_dock_unpin_bind_js,
    get_form_commit_bind_js,
    get_command_palette_js,
    get_module_tree_bind_js,
    get_viewport_matrix_js,
    get_workbench_layout_js,
)

APP_CSS = """
body {
  background: #f2f0ed;
  color: #000;
  font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans SC", sans-serif;
}
.stage1-shell {
  width: 100%;
  margin: 0;
  padding: 14px 20px 24px;
  height: auto;
  overflow: visible;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 100vh
}
.hero-bar {
  display: grid;
  grid-template-columns: auto 1fr;
  align-items: center;
  gap: 8px 16px;
  padding: 7px 18px;
  margin-bottom: 0;
  background: #1a1a1a;
  border: 1px solid #d0ccc6;
  border-radius: 0;
}
.hero-bar-title {
  font-size: 24px;
  font-weight: 700;
  color: #fff;
  letter-spacing: 0.15em;
}
.hero-bar-status-row {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}
.status-chip {
  display: inline-flex;
  align-items: center;
  padding: 3px 17px;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.08);
  color: rgba(255, 255, 255, 0.7);
  font-size: 12px;
  font-weight: 500;
}
.module-card,
.detail-card,
.form-card {
  border-radius: 0;
  border: 1px solid #d0ccc6;
  box-shadow: none;
}
.module-card,
.detail-card,
.form-card {
  background: #ffffff;
  padding: 10px;
}
.section-title {
  font-size: 13px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  font-weight: 700;
  color: #cc0000;
  margin-bottom: 12px;
}
.module-name {
  font-size: 22px;
  font-weight: 700;
  margin-bottom: 14px;
}
.kv-grid {
  display: grid;
  grid-template-columns: minmax(140px, 0.45fr) minmax(0, 1fr);
  gap: 8px 12px;
}
.kv-label {
  font-size: 12px;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: #888;
}
.kv-value {
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 13px;
  color: #000;
}
.assumption-pill {
  display: inline-flex;
  align-items: center;
  padding: 6px 10px;
  border-radius: 5px;
  background: rgba(204, 0, 0, 0.08);
  color: #cc0000;
  font-size: 12px;
  margin-right: 8px;
  margin-bottom: 8px;
}
.trace-box {
  display: grid;
  gap: 8px;
  margin-top: 12px;
}
.trace-row {
  display: grid;
  grid-template-columns: minmax(120px, 0.28fr) minmax(0, 0.42fr) minmax(0, 0.3fr);
  gap: 10px;
  padding: 10px 12px;
  border-radius: 5px;
  background: rgba(0, 0, 0, 0.03);
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 12px;
}
.form-card {
  margin-bottom: 15px;
}
.form-horizontal {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 15px;
}
.workbench-grid {
  display: grid;
  grid-template-columns: 340px minmax(0, 1fr) 380px;
  gap: 16px;
  align-items: start;
}
.workbench-cols {
  display: flex;
  align-items: stretch;
  flex: none;
  min-height: clamp(620px, 72vh, 900px);
  gap: 0;
}
.workbench-column {
  min-width: 0;
  overflow: auto;
  background: #fff;
  border: 1px solid #d0ccc6;
}
.col-left {
  width: var(--col-left-w, 300px);
  flex: none;
  transition: width 0.12s;
}
.col-left.collapsed {
  width: 36px;
}
.col-left.collapsed .module-tree,
.col-left.collapsed .selected-input-panel,
.col-left.collapsed .input-actions {
  display: none;
}
.col-left-rail {
  display: none;
  width: 100%;
  height: 100%;
  border: 0;
  background: #fff;
  color: #888;
  writing-mode: vertical-rl;
  letter-spacing: 3px;
  font-size: 10px;
  cursor: pointer;
  align-items: center;
  justify-content: flex-start;
  padding: 12px 0;
}
.col-left.collapsed .col-left-rail {
  display: flex;
}
.col-mid {
  flex: 1;
  min-width: 360px;
  display: flex;
  flex-direction: column;
  background: #f2f0ed;
}
.col-right {
  width: var(--col-right-w, 400px);
  flex: none;
  display: flex;
  flex-direction: column;
}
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
.workbench-grid .form-horizontal {
  grid-template-columns: 1fr;
}
.workbench-cols .form-horizontal {
  grid-template-columns: 1fr;
}
.module-tree {
  display: grid;
  gap: 8px;
  padding-bottom: 12px;
  border-bottom: 1px solid #d0ccc6;
}
.module-tree-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.left-collapse-btn,
.topology-tool-btn,
.dock-toggle,
.dock-tab,
.rt-tab {
  border: 1px solid #d0ccc6;
  background: #fff;
  color: #000;
  border-radius: 0;
  cursor: pointer;
}
.left-collapse-btn {
  font-size: 11px;
  padding: 4px 8px;
}
.module-tree-template {
  padding: 8px;
  border: 1px solid #d0ccc6;
  background: #f2f0ed;
  font-size: 12px;
  font-weight: 700;
}
.module-tree-title {
  margin: 8px 0 0;
}
.module-tree-root {
  display: grid;
  gap: 8px;
}
.module-tree-group {
  border: 1px solid #d0ccc6;
  background: #fff;
}
.module-tree-group-head {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  gap: 8px;
  align-items: center;
  width: 100%;
  padding: 8px;
  border: 0;
  border-bottom: 1px solid #d0ccc6;
  background: #f2f0ed;
  color: #000;
  text-align: left;
  border-radius: 0;
  cursor: pointer;
}
.module-tree-group-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  font-weight: 700;
}
.module-tree-group-status {
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 9px;
  letter-spacing: 0.08em;
  color: #cc0000;
}
.module-tree-group.collapsed .module-tree-group-status {
  color: #888;
}
.module-tree-group-body {
  display: grid;
  gap: 4px;
  padding: 6px;
}
.module-tree-group.collapsed .module-tree-group-body {
  display: none;
}
.module-tree-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
  width: 100%;
  padding: 7px 8px;
  border: 1px solid #d0ccc6;
  background: #fff;
  text-align: left;
  border-radius: 0;
  cursor: pointer;
}
.module-tree-item.active {
  border-color: #cc0000;
  background: #fff7f5;
}
.module-tree-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  font-weight: 700;
}
.module-tree-metric {
  display: inline-flex;
  gap: 4px;
  align-items: baseline;
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  color: #cc0000;
}
.module-tree-metric.muted {
  color: #aaa;
}
.module-tree-metric-label,
.module-tree-metric-unit {
  font-size: 9px;
  color: #aaa;
}
.module-tree-metric-value {
  font-size: 11px;
}
.selected-input-panel {
  padding-top: 12px;
}
.input-actions {
  padding-top: 10px;
}
.group-title-clickable {
  cursor: pointer;
  border-bottom: 1px solid rgba(204, 0, 0, 0.14);
}
.form-group {
  padding: 13px;
  border-radius: 5px;
  background: #faf8f5;
  border: 1px solid transparent;
}
.form-group-selected {
  border-color: #cc0000;
  background: #fff;
}
.form-group-linked {
  border-color: rgba(204, 0, 0, 0.24);
  background: #faf3f0;
}
.group-title {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 10px;
}
.subgroup-title {
  font-size: 14px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #888;
  margin: 12px 0 8px;
}
.error-banner {
  padding: 12px 14px;
  border-radius: 5px;
  background: rgba(204, 0, 0, 0.08);
  color: #cc0000;
  border: 1px solid rgba(204, 0, 0, 0.16);
  font-size: 13px;
  margin-bottom: 12px;
  white-space: pre-wrap;
}
.topology-container {
  position: relative;
  background: #f2f0ed;
  border: 1px solid #d0ccc6;
  padding: 16px;
  overflow: hidden;
}
.topology-scroll-area {
  flex: 1;
  overflow: hidden;
  min-height: 0;
  border: 1px solid #d0ccc6;
  background: #f2f0ed;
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
.topology-zoom-content {
  transform-origin: 0 0;
  width: max-content;
}
.topology-container .topology-canvas {
  transform: none;
}
.detail-frame-note {
  font-size: 10px;
  color: #888888;
  border-left: 2px solid #d0ccc6;
  padding: 4px 8px;
  margin-bottom: 8px;
}
.topology-toolbar {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px;
  margin-bottom: 8px;
  border: 1px solid #d0ccc6;
  background: #fff;
}
.topology-tool-btn {
  min-width: 30px;
  height: 26px;
}
.topology-zoom-level {
  min-width: 48px;
  text-align: right;
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 12px;
  color: #888;
}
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
#command-palette {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: none;
  justify-content: center;
  align-items: flex-start;
  padding-top: 12vh;
  background: rgba(0, 0, 0, 0.18);
}
.palette-dialog {
  width: min(560px, calc(100vw - 32px));
  max-height: min(520px, calc(100vh - 96px));
  display: flex;
  flex-direction: column;
  border: 1px solid #d0ccc6;
  border-radius: 0;
  background: #ffffff;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.14);
}
.palette-input {
  width: 100%;
  padding: 12px;
  border: 0;
  border-bottom: 1px solid #d0ccc6;
  border-radius: 0;
  box-sizing: border-box;
  font: inherit;
}
.palette-list { overflow: auto; padding: 6px; }
.palette-item {
  width: 100%;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 12px;
  padding: 8px 10px;
  border: 0;
  border-radius: 0;
  background: #ffffff;
  color: #000000;
  text-align: left;
  cursor: pointer;
}
.palette-item.active,
.palette-item:hover { background: #faf3f0; }
.palette-item-en { color: #888888; font-family: "SF Mono", "Fira Code", "Consolas", monospace; font-size: 11px; }
.topology-stage {
  display: grid;
  gap: 0;
  align-items: stretch;
  margin-bottom: 16px;
}
.popup-row {
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
  padding: 6px 0;
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
}
.popup-row:last-child {
  border-bottom: none;
}
.detail-output-row {
  grid-template-columns: minmax(150px, 1fr) minmax(84px, auto) auto;
}
.detail-output-row .popup-label {
  overflow-wrap: anywhere;
}
.detail-output-row .popup-value {
  text-align: right;
  white-space: nowrap;
}
.popup-label {
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #888;
}
.popup-value {
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 12px;
  color: #000;
}
.detail-section {
  border-top: 1px solid #d0ccc6;
  padding-top: 10px;
  margin-top: 12px;
}
.summary-card {
  border: 1px solid #d0ccc6;
  background: #fff;
  padding: 10px;
  margin-bottom: 8px;
  cursor: pointer;
}
.watch-panel {
  background: #f2f0ed;
  border-top: 1px solid #d0ccc6;
  padding: 10px 16px;
}
.watch-header {
  font-size: 9px;
  font-weight: 700;
  color: #888;
  letter-spacing: 2px;
  margin-bottom: 6px;
}
.watch-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.watch-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border: 1px solid #d0ccc6;
  background: #fff;
}
.watch-chip-label {
  font-size: 10px;
  color: #888;
}
.watch-chip-value {
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 12px;
  color: #cc0000;
}
.watch-unpin {
  border: 0;
  background: transparent;
  color: #888;
  cursor: pointer;
  font-size: 11px;
}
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
.workbench-dock.collapsed {
  height: 32px;
  min-height: 32px;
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
.dock-header {
  height: 32px;
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #d0ccc6;
  background: #f2f0ed;
}
.dock-tabs,
.rt-tabs {
  display: flex;
  align-items: center;
  gap: 0;
}
.dock-tab,
.rt-tab {
  height: 31px;
  padding: 0 14px;
  border-width: 0 1px 0 0;
  background: #f2f0ed;
  font-size: 12px;
}
.dock-tab.active,
.rt-tab.active {
  background: #fff;
  color: #cc0000;
  font-weight: 700;
}
.dock-toggle {
  height: 26px;
  margin-right: 6px;
  padding: 0 10px;
}
.dock-body {
  flex: 1;
  min-height: 0;
  overflow: auto;
}
.workbench-dock.collapsed .dock-body {
  display: none;
}
.dock-panel,
.rt-panel {
  display: none;
}
.dock-panel.active,
.rt-panel.active {
  display: block;
}
.right-tabs-card {
  margin-top: 12px;
  border-top: 1px solid #d0ccc6;
}
.rt-panel {
  padding-top: 10px;
}
.dock-placeholder {
  padding: 12px 16px;
  color: #888;
  font-size: 12px;
}
.wb-dock {
  margin-top: 12px;
  border: 1px solid #d0ccc6;
  background: #fff;
  padding: 10px;
  border-radius: 0;
}
.dock-grid {
  display: grid;
  grid-template-columns: minmax(220px, 0.8fr) minmax(280px, 1fr) minmax(280px, 1fr);
  gap: 12px;
}
.dock-panel {
  border: 1px solid #d0ccc6;
  background: #fbfaf9;
  padding: 10px;
  min-width: 0;
}
.dock-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.dock-status {
  margin-top: 8px;
  color: #888;
  font-size: 12px;
}
.sweep-chart {
  margin-top: 10px;
  max-height: 380px;
  overflow: auto;
}
.sweep-canvas-frame {
  min-height: 360px;
  border: 1px solid #d0ccc6;
  background: #fff;
  overflow: auto;
}
.sweep-svg-chart svg {
  display: block;
  width: 100%;
  height: auto;
}
@media (max-width: 1100px) {
  .stage1-shell {
    height: auto;
    min-height: 100vh;
    overflow: visible;
  }
  .form-horizontal {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .workbench-grid {
    grid-template-columns: 1fr;
  }
  .workbench-cols {
    flex-direction: column;
    flex: none;
    overflow: visible;
  }
  .col-left,
  .col-mid,
  .col-right {
    width: 100%;
    flex: 1 1 auto;
    overflow: visible;
  }
  .wb-handle {
    display: none;
  }
  .workbench-grid .form-horizontal {
    grid-template-columns: 1fr;
  }
  .topology-stage {
    grid-template-columns: 1fr !important;
  }
  .dock-grid {
    grid-template-columns: 1fr;
  }
  .workbench-dock {
    height: auto;
    min-height: 140px;
  }
  .workbench-dock.collapsed {
    height: 32px;
    min-height: 32px;
  }
}
body.results-stale .col-right,
body.results-stale .workbench-dock,
body.results-stale .topo-metric-band,
body.results-stale .module-tree-metric {
  opacity: 0.45;
  transition: opacity 0.2s ease;
}
/* 全局按钮直角：覆盖 Quasar 默认 3px 圆角，符合精密工程风零圆角规范 */
.q-btn {
  border-radius: 0;
}
/* 诊断条目：中文块名 / 来源标签 / 报警文本之间保持清晰间距，避免文字粘连 */
.diagnostic-row {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px;
  padding: 6px 4px;
  border-bottom: 1px solid #efece7;
  font-size: 12px;
}
.diagnostic-block {
  font-weight: 700;
  color: #000;
  margin-right: 8px;
}
.diagnostic-source {
  color: #888;
  font-size: 11px;
  letter-spacing: 1px;
  margin-right: 8px;
}
.diagnostic-message {
  color: #333;
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
}
.diagnostic-error .diagnostic-message {
  color: #cc0000;
}
/* 载入模型上传控件：覆盖 Quasar 默认蓝色为全站精密工程风（白底 / 暖灰直角边框 / 黑字 / 红强调） */
.model-upload.q-uploader {
  width: 100%;
  border: 1px solid #d0ccc6;
  border-radius: 0;
  box-shadow: none;
  background: #ffffff;
  font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans SC", sans-serif;
}
.model-upload .q-uploader__header {
  background: #f2f0ed;
  color: #000;
}
.model-upload .q-uploader__title,
.model-upload .q-uploader__subtitle,
.model-upload .q-uploader__header .q-btn {
  color: #000;
}
.model-upload .q-uploader__spinner,
.model-upload .q-spinner {
  color: #cc0000;
}
.model-upload .q-uploader__progress,
.model-upload .q-linear-progress {
  color: #cc0000;
}
.model-upload .q-uploader__file {
  border-radius: 0;
}
"""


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
    cases: dict[str, dict[str, Any]] = field(default_factory=dict)
    active_case_name: str | None = None
    compare: CompareState | None = None
    compare_input_a: DualPinionInput | None = None
    compare_result_a: DualPinionResult | None = None
    sweep_runs: list[SweepRun] = field(default_factory=list)
    sweep_run_seq: int = 0
    sweep_status_text: str = ""
    sweep_selected_param: str = ""


def build_initial_state() -> WorkbenchState:
    """构造首屏默认已计算状态。"""
    return _build_computed_state(
        build_default_stage1_input(),
        build_default_dual_pinion_extras(),
        status_text="示例参数",
    )


def recalculate_from_form_data(form_data: dict[str, Any], previous_state: WorkbenchState) -> WorkbenchState:
    """根据当前表单值重新计算工作台状态。"""
    normalized_form_data = deepcopy(form_data)
    extras_data = normalized_form_data.pop(
        "dual_extras",
        previous_state.extras.model_dump(mode="json"),
    )
    try:
        input_data, extras, dual_input_data, dual_result = _solve_form_snapshot(
            {**normalized_form_data, "dual_extras": extras_data},
            fallback_extras=previous_state.extras,
        )
    except ValidationError as exc:
        restored_form = {**normalized_form_data, "dual_extras": extras_data}
        return _preserve_last_success_state(
            previous_state,
            form_data=restored_form,
            error_message=_format_validation_error(exc),
            status_text="校验失败",
        )
    except Exception as exc:
        restored_form = {**normalized_form_data, "dual_extras": extras_data}
        return _preserve_last_success_state(
            previous_state,
            form_data=restored_form,
            error_message=str(exc),
            status_text="计算失败",
        )

    try:
        return _build_computed_state(
            input_data,
            extras,
            status_text="已重新计算",
            previous_state=previous_state,
            solved_dual=(dual_input_data, dual_result),
        )
    except Exception as exc:
        restored_form = {**normalized_form_data, "dual_extras": extras_data}
        return _preserve_last_success_state(
            previous_state,
            form_data=restored_form,
            error_message=str(exc),
            status_text="计算失败",
        )


def _solve_form_snapshot(
    form_data: dict[str, Any],
    *,
    fallback_extras: DualPinionExtras | None = None,
) -> tuple[Stage1Input, DualPinionExtras, DualPinionInput, DualPinionResult]:
    """从表单快照校验并完成一次完整双小齿轮求解。"""
    normalized_form_data = deepcopy(form_data)
    extras_data = normalized_form_data.pop(
        "dual_extras",
        (fallback_extras or build_default_dual_pinion_extras()).model_dump(mode="json"),
    )
    input_data = Stage1Input.model_validate(normalized_form_data)
    extras = DualPinionExtras.model_validate(extras_data)
    dual_input_data = build_dual_pinion_input(input_data, extras)
    return input_data, extras, dual_input_data, build_dual_pinion_result(dual_input_data)


def reset_to_default_state(previous_state: WorkbenchState | None = None) -> WorkbenchState:
    """恢复到默认示例状态。"""
    return _build_computed_state(
        build_default_stage1_input(),
        build_default_dual_pinion_extras(),
        status_text="示例参数",
        previous_state=previous_state,
        clear_selection=True,
        clear_case_context=True,
    )


def is_state_dirty(state: WorkbenchState) -> bool:
    """当前表单值是否已偏离最近一次成功求解的输入快照。"""
    if state.solved_form_snapshot is None:
        return False
    return state.form_data != state.solved_form_snapshot


def can_save_current_case(state: WorkbenchState) -> bool:
    """非 dirty 状态下当前工况是否可直接保存。

    判据：存在有效求解结果，且当前表单等于最近一次成功求解快照。
    据此即使残留历史错误横幅（如载入损坏 `.epsmodel` 仅写入 error_message
    而未改动仍然有效的解），也应允许保存当前有效工况，而不是以残留
    error_message 误判失败。
    """
    return (
        state.dual_result is not None
        and state.solved_form_snapshot is not None
        and state.form_data == state.solved_form_snapshot
    )


def status_chip_text(state: WorkbenchState) -> str:
    """状态 chip 文案：错误优先，其次脏状态，最后沿用求解状态。"""
    if state.error_message:
        return state.status_text
    if is_state_dirty(state):
        return "输入已修改 · 结果待更新"
    return state.status_text


def parse_topology_event_args(args: Any) -> tuple[str, str]:
    """解析拓扑桥接事件的 block_id / click_type。"""
    if not isinstance(args, dict):
        return "", ""
    payload = args.get("detail", args)
    if not isinstance(payload, dict):
        return "", ""
    block_id = payload.get("blockId", "")
    click_type = payload.get("clickType", "")
    return (
        block_id if isinstance(block_id, str) else "",
        click_type if isinstance(click_type, str) else "",
    )


def handle_topology_event(state: WorkbenchState, *, block_id: str, click_type: str) -> WorkbenchState:
    """根据拓扑桥接事件更新三栏单一选中态。"""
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
    next_selection = reduce_selection(state.selection, block_id=block_id, click_type=click_type)
    if click_type == "click":
        next_selection = replace(next_selection, linked_group=None)
    return replace(state, selection=next_selection)


def get_active_detail_model(state: WorkbenchState) -> DetailModel | None:
    """返回当前选中块的右栏详情；未选中时返回 None。"""
    if state.dual_result is None or state.selection.selected_block_id is None:
        return None
    return build_dual_detail_model(
        state.selection.selected_block_id,
        state.dual_input_data,
        state.dual_result,
    )


def get_active_summary(state: WorkbenchState) -> list[SummaryEntry]:
    """返回右栏摘要态模型。"""
    if state.dual_result is None:
        return []
    return build_summary_model(state.dual_input_data, state.dual_result)


def _topology_values_for_state(state: WorkbenchState) -> dict[str, dict[str, float | str]]:
    """根据当前模式返回单值或已缓存的 A/B 拓扑值。"""
    if (
        state.compare is not None
        and state.compare_result_a is not None
        and state.dual_result is not None
    ):
        return build_compare_block_values(state.compare_result_a, state.dual_result)
    return build_dual_topology_block_values(state.dual_result) if state.dual_result is not None else {}


def _compare_summary_for_state(
    state: WorkbenchState,
) -> tuple[list[SummaryEntry], list[SummaryEntry]] | None:
    """返回已缓存 A 与当前实时 B 的摘要；渲染过程不触发求解。"""
    if (
        state.compare is None
        or state.compare_input_a is None
        or state.compare_result_a is None
        or state.dual_result is None
    ):
        return None
    return (
        build_summary_model(state.compare_input_a, state.compare_result_a),
        build_summary_model(state.dual_input_data, state.dual_result),
    )


def _linked_block_ids_for_state(state: WorkbenchState) -> tuple[str, ...]:
    """根据选中块和左栏表单组生成拓扑浅高亮 block 集合。"""
    linked: set[str] = set()
    if state.selection.selected_block_id is not None:
        group_key = form_group_for_block(state.selection.selected_block_id)
        if group_key is not None:
            linked.update(blocks_for_form_group(group_key))
    if state.selection.linked_group is not None:
        linked.update(blocks_for_form_group(state.selection.linked_group))
    if state.selection.selected_block_id is not None:
        linked.discard(state.selection.selected_block_id)
    return tuple(sorted(linked))


def form_group_state_class(state: WorkbenchState, group_key: str) -> str:
    """返回左栏表单组相对于当前拓扑选择的视觉状态 class。"""
    group_blocks = set(blocks_for_form_group(group_key))
    if state.selection.selected_block_id in group_blocks:
        return "form-group-selected"
    linked = set(_linked_block_ids_for_state(state))
    if group_blocks.intersection(linked):
        return "form-group-linked"
    return ""


def pin_watch_item(state: WorkbenchState, item: WatchItem) -> WorkbenchState:
    """把观测点加入 watch panel，并基于当前结果刷新。"""
    next_watch_state = _clone_watch_state(state.watch_state)
    next_watch_state.add_item(item)
    if state.dual_result is not None:
        next_watch_state.refresh(_build_block_results_for_state(state))
    return replace(state, watch_state=next_watch_state)


def unpin_watch_item(state: WorkbenchState, label: str) -> WorkbenchState:
    """移除观测点并刷新 watch panel。"""
    next_watch_state = _clone_watch_state(state.watch_state)
    next_watch_state.remove_item(label)
    if state.dual_result is not None:
        next_watch_state.refresh(_build_block_results_for_state(state))
    return replace(state, watch_state=next_watch_state)


def _build_computed_state(
    input_data: Stage1Input,
    extras: DualPinionExtras,
    *,
    status_text: str,
    previous_state: WorkbenchState | None = None,
    clear_selection: bool = False,
    clear_case_context: bool = False,
    solved_dual: tuple[DualPinionInput, DualPinionResult] | None = None,
) -> WorkbenchState:
    if solved_dual is None:
        dual_input_data = build_dual_pinion_input(input_data, extras)
        dual_result = build_dual_pinion_result(dual_input_data)
    else:
        dual_input_data, dual_result = solved_dual
    watch_state = _clone_watch_state(previous_state.watch_state) if previous_state is not None else WatchPanelState()
    if previous_state is None or clear_selection:
        selection = TopologySelectionState()
    else:
        selection = previous_state.selection
    watch_state.refresh(build_dual_pinion_block_results(dual_input_data, dual_result))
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
        cases=deepcopy(previous_state.cases) if previous_state is not None else {},
        active_case_name=(
            None if clear_case_context or previous_state is None else previous_state.active_case_name
        ),
        compare=None if clear_case_context or previous_state is None else previous_state.compare,
        compare_input_a=(
            None if clear_case_context or previous_state is None else previous_state.compare_input_a
        ),
        compare_result_a=(
            None if clear_case_context or previous_state is None else previous_state.compare_result_a
        ),
        sweep_runs=[] if clear_case_context or previous_state is None else list(previous_state.sweep_runs),
        sweep_run_seq=0 if clear_case_context or previous_state is None else previous_state.sweep_run_seq,
        sweep_status_text="" if clear_case_context or previous_state is None else previous_state.sweep_status_text,
        sweep_selected_param=(
            "" if clear_case_context or previous_state is None else previous_state.sweep_selected_param
        ),
    )


def _preserve_last_success_state(
    previous_state: WorkbenchState,
    *,
    form_data: dict[str, Any],
    error_message: str,
    status_text: str,
) -> WorkbenchState:
    return WorkbenchState(
        input_data=previous_state.input_data,
        extras=previous_state.extras,
        dual_input_data=previous_state.dual_input_data,
        form_data=form_data,
        dual_result=previous_state.dual_result,
        error_message=error_message,
        status_text=status_text,
        selection=previous_state.selection,
        watch_state=_clone_watch_state(previous_state.watch_state),
        solved_form_snapshot=previous_state.solved_form_snapshot,
        cases=deepcopy(previous_state.cases),
        active_case_name=previous_state.active_case_name,
        compare=previous_state.compare,
        compare_input_a=previous_state.compare_input_a,
        compare_result_a=previous_state.compare_result_a,
        sweep_runs=list(previous_state.sweep_runs),
        sweep_run_seq=previous_state.sweep_run_seq,
        sweep_status_text=previous_state.sweep_status_text,
        sweep_selected_param=previous_state.sweep_selected_param,
    )


def _clone_watch_state(source: WatchPanelState) -> WatchPanelState:
    return WatchPanelState(items=list(source.items), current_values=dict(source.current_values))


def _build_block_results_for_state(state: WorkbenchState) -> dict[str, BlockResult]:
    if state.dual_result is None:
        return {}
    return build_dual_pinion_block_results(state.dual_input_data, state.dual_result)


_APP_TITLE = "EPS Stage1 Workbench"


def _prepare_cache_env() -> tuple[str, str]:
    """在系统临时目录下准备 matplotlib/缓存目录并写入环境变量（Win/Mac 通用）。"""
    tmp_root = tempfile.gettempdir()
    mpl_dir = os.path.join(tmp_root, "epsloadpath-mpl")
    cache_dir = os.path.join(tmp_root, "epsloadpath-cache")
    os.environ.setdefault("MPLCONFIGDIR", mpl_dir)
    os.environ.setdefault("XDG_CACHE_HOME", cache_dir)
    os.makedirs(os.environ["MPLCONFIGDIR"], exist_ok=True)
    os.makedirs(os.environ["XDG_CACHE_HOME"], exist_ok=True)
    return os.environ["MPLCONFIGDIR"], os.environ["XDG_CACHE_HOME"]


def _run_kwargs(native: bool) -> dict[str, Any]:
    """构造 ui.run 参数：native 桌面窗口 或 本地 Web（show=False，等同旧行为）。"""
    kwargs: dict[str, Any] = {"title": _APP_TITLE, "reload": False}
    if native:
        # native 模式经 pywebview 弹原生窗口，自动挑空闲端口，无需 host/show
        kwargs["native"] = True
    else:
        kwargs["host"] = "127.0.0.1"
        kwargs["show"] = False
    return kwargs


def main(*, native: bool = False) -> None:
    """启动 NiceGUI 工作台。native=True 时以独立桌面窗口运行（打包场景）。"""
    _prepare_cache_env()

    try:
        from nicegui import ui
        from nicegui import run as nicegui_run
    except ModuleNotFoundError as exc:
        raise SystemExit("缺少 nicegui 依赖，请先安装项目依赖后再启动 UI。") from exc

    original_setup = nicegui_run.setup

    def safe_setup() -> None:
        try:
            original_setup()
        except PermissionError:
            nicegui_run.process_pool = None
            logging.warning("当前环境不允许创建 NiceGUI 进程池，已降级为无线程池 CPU worker 模式。")

    nicegui_run.setup = safe_setup
    ui.add_css(APP_CSS, shared=True)

    @ui.page("/")
    def page() -> None:
        # 每个浏览器连接独立持有一份状态，避免多标签/刷新互相污染
        state_holder = {"state": build_initial_state()}

        def on_reset() -> None:
            state_holder["state"] = reset_to_default_state(state_holder["state"])
            render.refresh()

        def on_recalculate() -> None:
            state_holder["state"] = recalculate_from_form_data(
                state_holder["state"].form_data,
                state_holder["state"],
            )
            render.refresh()

        def on_form_commit() -> None:
            # 仅在表单真正变脏时重算，避免 Tab 巡航触发无谓 refresh
            if is_state_dirty(state_holder["state"]):
                on_recalculate()

        def on_save_case(name: str) -> None:
            """将当前有效表单存为命名快照。"""
            saved_name = name.strip()
            if not saved_name:
                return
            state = state_holder["state"]
            if is_state_dirty(state):
                # dirty：先事务式重算，失败则拒绝保存
                candidate = recalculate_from_form_data(deepcopy(state.form_data), state)
                if candidate.error_message:
                    state_holder["state"] = replace(
                        state,
                        error_message=f"工况保存失败：{candidate.error_message}",
                        status_text="工况保存失败",
                    )
                    render.refresh()
                    return
            elif can_save_current_case(state):
                # 非 dirty 且有有效解：可直接保存，忽略残留历史 error_message
                candidate = state
            else:
                state_holder["state"] = replace(
                    state,
                    error_message="工况保存失败：当前无有效求解结果",
                    status_text="工况保存失败",
                )
                render.refresh()
                return
            # 覆盖保存命中当前对比的 A 端点时，用本次求解结果同步刷新 A 缓存，
            # 避免拓扑/摘要仍显示旧 A 快照（candidate 已持有有效解，无需重算）。
            compare_input_a = candidate.compare_input_a
            compare_result_a = candidate.compare_result_a
            if candidate.compare is not None and saved_name == candidate.compare.case_a:
                compare_input_a = candidate.dual_input_data
                compare_result_a = candidate.dual_result
            state_holder["state"] = replace(
                candidate,
                cases=save_case(candidate.cases, saved_name, candidate.form_data),
                active_case_name=saved_name,
                compare_input_a=compare_input_a,
                compare_result_a=compare_result_a,
            )
            render.refresh()

        def on_load_case(name: str) -> None:
            """事务式载入已保存工况；求解失败时保持现有状态。"""
            state = state_holder["state"]
            snapshot = state.cases.get(name)
            if snapshot is None:
                return
            candidate = recalculate_from_form_data(deepcopy(snapshot), state)
            if candidate.error_message:
                state_holder["state"] = replace(
                    state,
                    error_message=f"工况 {name} 载入失败：{candidate.error_message}",
                    status_text="工况载入失败",
                )
            else:
                # 退出对比时成组清理 A 缓存，对齐 on_exit_compare / on_delete_case。
                state_holder["state"] = replace(
                    candidate,
                    active_case_name=name,
                    compare=None,
                    compare_input_a=None,
                    compare_result_a=None,
                )
            render.refresh()

        def on_delete_case(name: str) -> None:
            """删除工况；删除对比端点时退出对比。"""
            state = state_holder["state"]
            comparison = state.compare
            if comparison is not None and name in (comparison.case_a, comparison.case_b):
                comparison = None
            state_holder["state"] = replace(
                state,
                cases=delete_case(state.cases, name),
                active_case_name=None if state.active_case_name == name else state.active_case_name,
                compare=comparison,
                compare_input_a=None if comparison is None else state.compare_input_a,
                compare_result_a=None if comparison is None else state.compare_result_a,
            )
            render.refresh()

        def on_enter_compare(case_a: str | None, case_b: str | None) -> None:
            """以当前状态事务式切换到 B，并保留 A 快照作为对比基准。"""
            if not case_a or not case_b or case_a == case_b:
                return
            state = state_holder["state"]
            snapshot = state.cases.get(case_b)
            if case_a not in state.cases or snapshot is None:
                return
            candidate = recalculate_from_form_data(deepcopy(snapshot), state)
            if candidate.error_message:
                state_holder["state"] = replace(
                    state,
                    error_message=f"进入对比失败：{candidate.error_message}",
                    status_text="进入对比失败",
                )
            else:
                try:
                    _, _, result_a_input, result_a = _solve_form_snapshot(
                        state.cases[case_a], fallback_extras=state.extras
                    )
                except Exception as exc:
                    # 宽捕获对齐其他求解入口：UnsupportedConfigurationError 等
                    # 非 ValueError 异常也需保留原状态并显示错误横幅，不得逃逸回调
                    state_holder["state"] = replace(
                        state,
                        error_message=f"进入对比失败：{exc}",
                        status_text="进入对比失败",
                    )
                else:
                    state_holder["state"] = replace(
                        candidate,
                        active_case_name=case_b,
                        compare=CompareState(case_a, case_b),
                        compare_input_a=result_a_input,
                        compare_result_a=result_a,
                    )
            render.refresh()

        def on_exit_compare() -> None:
            """退出对比但保留当前实时 B 工作副本。"""
            state_holder["state"] = replace(
                state_holder["state"],
                compare=None,
                compare_input_a=None,
                compare_result_a=None,
            )
            render.refresh()

        def on_set_sweep_run_visible(run_id: str, visible: bool) -> None:
            """更新一条扫描记录的可见性。"""
            state = state_holder["state"]
            state_holder["state"] = replace(
                state,
                sweep_runs=[
                    replace(run, visible=visible) if run.id == run_id else run
                    for run in state.sweep_runs
                ],
            )
            render.refresh()

        def on_delete_sweep_run(run_id: str) -> None:
            """删除一条扫描记录，不影响当前工况或其他 run。"""
            state = state_holder["state"]
            state_holder["state"] = replace(
                state,
                sweep_runs=[run for run in state.sweep_runs if run.id != run_id],
            )
            render.refresh()

        def on_add_sweep_run(run: SweepRun) -> None:
            """追加扫描记录并刷新 dock，保留既有历史曲线。

            记录编号取会话内单调递增的 ``sweep_run_seq``（而非 ``len(runs)+1``），
            删除历史 run 后新 run 不会与既存 run 重名。成功文案写入
            ``sweep_status_text``，由 dock 在 refresh 后渲染显示（旧实现在 refresh
            前对已 detach 的 label 调用 set_text，成功提示永不出现）。
            """
            state = state_holder["state"]
            next_seq = state.sweep_run_seq + 1
            labeled_run = replace(run, label=f"{run.param_path} · {next_seq}")
            state_holder["state"] = replace(
                state,
                sweep_runs=[*state.sweep_runs, labeled_run],
                sweep_run_seq=next_seq,
                sweep_status_text=f"已完成 {run.param_path} 扫描，共 {len(run.df)} 点。",
                sweep_selected_param=run.param_path,
            )
            render.refresh()

        def on_select_sweep_param(param_label: str) -> None:
            """切换扫描参数：记入 state 并刷新小图区与叠加标注。"""
            state = state_holder["state"]
            if param_label == state.sweep_selected_param:
                return
            state_holder["state"] = replace(state, sweep_selected_param=param_label)
            render.refresh()

        def on_import_model(cases: dict[str, dict[str, Any]], active_case: str) -> None:
            """对已完成格式校验的模型文件做 active 工况预求解后一次性提交。"""
            state = state_holder["state"]
            candidate = recalculate_from_form_data(deepcopy(cases[active_case]), state)
            if candidate.error_message:
                state_holder["state"] = replace(
                    state,
                    error_message=f"模型载入失败：{candidate.error_message}",
                    status_text="模型载入失败",
                )
            else:
                # 跨模型曲线叠加没有物理意义：载入新模型时清空历史扫描 run，
                # 并复位扫描编号/选中参数，附状态文案说明已清空。
                had_runs = bool(state.sweep_runs)
                state_holder["state"] = replace(
                    candidate,
                    cases=deepcopy(cases),
                    active_case_name=active_case,
                    compare=None,
                    compare_input_a=None,
                    compare_result_a=None,
                    status_text=f"已载入模型：{active_case}",
                    sweep_runs=[],
                    sweep_run_seq=0,
                    sweep_selected_param="",
                    sweep_status_text="已清空历史扫描曲线（跨模型不可叠加）。" if had_runs else "",
                )
            render.refresh()

        def on_model_error(message: str) -> None:
            """显示模型导入失败横幅，但不改变当前求解、工况和扫描数据。"""
            state = state_holder["state"]
            state_holder["state"] = replace(
                state,
                error_message=f"模型载入失败：{message}",
                status_text="模型载入失败",
            )
            render.refresh()

        @ui.refreshable
        def render() -> None:
            state = state_holder["state"]
            detail_model = get_active_detail_model(state)
            summary = get_active_summary(state)
            compare_summary = _compare_summary_for_state(state)
            linked_block_ids = _linked_block_ids_for_state(state)

            def on_pin(item: WatchItem) -> None:
                state_holder["state"] = pin_watch_item(state_holder["state"], item)
                render.refresh()

            def on_unpin(label: str) -> None:
                state_holder["state"] = unpin_watch_item(state_holder["state"], label)
                render.refresh()

            def on_select_group(group_key: str) -> None:
                state_holder["state"] = replace(
                    state_holder["state"],
                    selection=replace(state_holder["state"].selection, linked_group=group_key),
                )
                render.refresh()

            def on_select_block(block_id: str) -> None:
                state_holder["state"] = handle_topology_event(
                    state_holder["state"],
                    block_id=block_id,
                    click_type="click",
                )
                render.refresh()

            def on_palette_select_block(block_id: str) -> None:
                """命令面板跳转必须保持目标选中，不能复用单击的 toggle 语义。"""
                if block_id not in SELECTABLE_BLOCKS:
                    return
                selection = state_holder["state"].selection
                state_holder["state"] = replace(
                    state_holder["state"],
                    selection=replace(
                        selection,
                        selected_block_id=block_id,
                        linked_group=None,
                        view_mode="topology",
                        detail_block_id=None,
                    ),
                )
                render.refresh()

            def on_view_back() -> None:
                state_holder["state"] = handle_topology_event(
                    state_holder["state"],
                    block_id="",
                    click_type="escape",
                )
                render.refresh()

            def _handle_bridge_event(e: Any) -> None:
                block_id, click_type = parse_topology_event_args(e.args)
                state_holder["state"] = handle_topology_event(
                    state_holder["state"],
                    block_id=block_id,
                    click_type=click_type,
                )
                render.refresh()

            with ui.element("div").classes("stage1-shell"):
                _render_hero(ui, state, on_reset, on_recalculate)
                # 错误横幅置顶：紧跟顶栏，无需滚动即可看到校验/计算失败原因
                if state.error_message:
                    ui.html(f'<div class="error-banner">{escape(state.error_message)}</div>')
                if state.dual_result is not None:
                    render_workbench(
                        ui,
                        state,
                        detail_model,
                        summary,
                        compare_summary,
                        linked_block_ids,
                        on_recalculate,
                        on_form_commit,
                        on_select_group,
                        on_select_block,
                        on_palette_select_block,
                        _handle_bridge_event,
                        on_view_back,
                        on_pin,
                        on_unpin,
                        on_save_case,
                        on_load_case,
                        on_delete_case,
                        on_enter_compare,
                        on_exit_compare,
                        on_set_sweep_run_visible,
                        on_delete_sweep_run,
                        on_add_sweep_run,
                        on_select_sweep_param,
                        on_import_model,
                        on_model_error,
                    )

        render()

    ui.run(**_run_kwargs(native))


def render_workbench(
    ui: Any,
    state: WorkbenchState,
    detail_model: DetailModel | None,
    summary: list[SummaryEntry],
    compare_summary: tuple[list[SummaryEntry], list[SummaryEntry]] | None,
    linked_block_ids: tuple[str, ...],
    on_recalculate: Callable[[], None],
    on_form_commit: Callable[[], None],
    on_select_group: Callable[[str], None],
    on_select_block: Callable[[str], None],
    on_palette_select_block: Callable[[str], None],
    topology_bridge_handler: Callable[[Any], None],
    on_view_back: Callable[[], None],
    on_pin: Callable[[WatchItem], None],
    on_unpin: Callable[[str], None],
    on_save_case: Callable[[str], None],
    on_load_case: Callable[[str], None],
    on_delete_case: Callable[[str], None],
    on_enter_compare: Callable[[str | None, str | None], None],
    on_exit_compare: Callable[[], None],
    on_set_sweep_run_visible: Callable[[str, bool], None],
    on_delete_sweep_run: Callable[[str], None],
    on_add_sweep_run: Callable[[SweepRun], None],
    on_select_sweep_param: Callable[[str], None],
    on_import_model: Callable[[dict[str, dict[str, Any]], str], None],
    on_model_error: Callable[[str], None],
) -> None:
    """渲染全宽三栏工作台与底部 dock。"""
    bridge = ui.element("div").style("display:none")
    bridge.props('data-topo-bridge="1"')
    bridge.on("block_event", topology_bridge_handler, ["detail"])
    bridge.on("palette_select_event", lambda e: on_palette_select_block(_parse_tree_event_block_id(e.args)), ["detail"])
    with ui.element("div").classes("workbench-cols"):
        _render_input_column(ui, state, on_recalculate, on_form_commit, on_select_group, on_select_block)
        ui.html('<div class="wb-handle" data-resize="left"><span class="wb-handle-grip"></span></div>')
        _render_topology_column(ui, state, linked_block_ids, bridge.id, on_view_back)
        ui.html('<div class="wb-handle" data-resize="right"><span class="wb-handle-grip"></span></div>')
        _render_detail_column(
            ui,
            state,
            detail_model,
            summary,
            compare_summary,
            on_pin,
            on_select_block,
        )
    _render_dock(
        ui,
        state,
        on_unpin,
        on_save_case,
        on_load_case,
        on_delete_case,
        on_enter_compare,
        on_exit_compare,
        on_set_sweep_run_visible,
        on_delete_sweep_run,
        on_select_block,
        on_add_sweep_run,
        on_select_sweep_param,
        on_import_model,
        on_model_error,
    )
    _render_command_palette(ui)
    ui.run_javascript(get_workbench_layout_js())
    ui.run_javascript(get_command_palette_js(bridge.id))
    ui.run_javascript(get_viewport_matrix_js())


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


def _render_topology_column(
    ui: Any,
    state: WorkbenchState,
    linked_block_ids: tuple[str, ...],
    bridge_element_id: int,
    on_view_back: Callable[[], None],
) -> None:
    """渲染三栏中间拓扑列。"""
    with ui.element("div").classes("workbench-column topology-container col-mid"):
        if state.selection.view_mode == "shaft_detail" and state.selection.detail_block_id:
            _render_shaft_detail_view(ui, state, on_view_back)
            return
        values = _topology_values_for_state(state)
        warning_flags = (
            build_block_warning_flags(state.dual_input_data, state.dual_result)
            if state.dual_result is not None
            else {}
        )
        ui.html(build_zoom_toolbar_html())
        with ui.element("div").classes("topology-scroll-area"):
            with ui.element("div").classes("topology-zoom-content"):
                ui.html(
                    render_topology_html(
                        values,
                        selected_block_id=state.selection.selected_block_id,
                        linked_block_ids=linked_block_ids,
                        bearing_fix_flags=build_bearing_fix_flags(state.dual_input_data),
                        warning_flags=warning_flags,
                    )
                )
                probes = build_probe_labels_html(state.watch_state)
                if probes:
                    ui.html(probes)
        bind_js = get_topology_bind_js(bridge_element_id)
        ui.run_javascript(bind_js)


def _render_shaft_detail_view(ui: Any, state: WorkbenchState, on_back: Callable[[], None]) -> None:
    """渲染轴详图下钻内容，外层中栏容器由调用方唯一创建。"""
    block_id = state.selection.detail_block_id
    title = BLOCK_TITLES.get(block_id, block_id)
    with ui.element("div").classes("shaft-detail-view"):
        with ui.element("div").classes("shaft-detail-breadcrumb"):
            ui.button("拓扑", on_click=on_back).props("flat dense no-caps color=grey-8 size=sm")
            ui.html(f'<span class="breadcrumb-sep">›</span><span class="breadcrumb-cur">{escape(title)}</span>')
        layout = build_shaft_layout(block_id, state.input_data, state.extras)
        if layout is not None:
            ui.html(f'<div class="shaft-detail-svg">{render_shaft_svg(layout)}</div>')
        else:
            ui.html('<div class="dock-status">该轴暂无详图数据。</div>')


def _render_command_palette(ui: Any) -> None:
    """渲染命令面板静态 DOM；事件和键盘处理由客户端脚本统一管理。"""
    items = []
    for entry in build_palette_entries():
        block_id = escape(entry["block_id"], quote=True)
        label_cn = escape(entry["label_cn"])
        label_en = escape(entry["label_en"])
        items.append(
            f'<button class="palette-item" type="button" data-block-id="{block_id}" '
            f'data-cn="{escape(entry["label_cn"], quote=True)}" '
            f'data-en="{escape(entry["label_en"], quote=True)}">'
            f'<span>{label_cn}</span><span class="palette-item-en">{label_en or block_id}</span></button>'
        )
    ui.html(
        '<div id="command-palette" role="dialog" aria-label="跳转模块">'
        '<div class="palette-dialog">'
        '<input class="palette-input" type="text" placeholder="输入模块名称或 block_id">'
        f'<div class="palette-list">{"".join(items)}</div>'
        "</div></div>"
    )


def _render_dock(
    ui: Any,
    state: WorkbenchState,
    on_unpin: Callable[[str], None],
    on_save_case: Callable[[str], None],
    on_load_case: Callable[[str], None],
    on_delete_case: Callable[[str], None],
    on_enter_compare: Callable[[str | None, str | None], None],
    on_exit_compare: Callable[[], None],
    on_set_sweep_run_visible: Callable[[str, bool], None],
    on_delete_sweep_run: Callable[[str], None],
    on_select_block: Callable[[str], None],
    on_add_sweep_run: Callable[[SweepRun], None],
    on_select_sweep_param: Callable[[str], None],
    on_import_model: Callable[[dict[str, dict[str, Any]], str], None],
    on_model_error: Callable[[str], None],
) -> None:
    """渲染底部 dock：Watch、Sweep、工况与导出。"""
    diagnostics = build_diagnostics_model(
        state.dual_input_data,
        state.dual_result,
        state.error_message,
    )
    diagnostics_label = f"诊断 ({len(diagnostics)})" if diagnostics else "诊断 DIAGNOSTICS"
    with ui.element("div").classes("workbench-dock"):
        ui.html('<div class="dock-resize-handle" aria-label="调整底部区域高度"></div>')
        ui.html(
            '<div class="dock-header">'
            '<div class="dock-tabs">'
            '<button data-dock-tab="watch" class="dock-tab active" type="button">WATCH 监视</button>'
            '<button data-dock-tab="sweep" class="dock-tab" type="button">SWEEP 扫描</button>'
            '<button data-dock-tab="cases" class="dock-tab" type="button">工况 CASES</button>'
            f'<button data-dock-tab="diagnostics" class="dock-tab" type="button">{diagnostics_label}</button>'
            '<button data-dock-tab="export" class="dock-tab" type="button">导出</button>'
            "</div>"
            '<button id="dock-toggle" class="dock-toggle" type="button">收起</button>'
            "</div>"
        )
        with ui.element("div").classes("dock-body"):
            with ui.element("div").classes("dock-panel active").props("data-dock-panel=watch"):
                ui.html('<div class="subgroup-title">Watch</div>')
                _render_watch_panel(ui, state.watch_state, on_unpin)

            with ui.element("div").classes("dock-panel").props("data-dock-panel=sweep"):
                ui.html('<div class="subgroup-title">Sweep</div>')
                graph_for_options = _build_dual_pinion_graph_structure()
                _set_static_inputs(graph_for_options, state.dual_input_data)
                options = build_sweep_param_options(graph_for_options)
                if not options:
                    ui.label("当前 graph 没有可直接 set_input 的数值静态端口。").classes("text-sm text-grey-6")
                else:
                    labels = [option["label"] for option in options]
                    last_path = state.sweep_runs[-1].param_path if state.sweep_runs else ""
                    default_label = next(
                        (option["label"] for option in options if option["label"] == last_path),
                        labels[0],
                    )
                    # 优先沿用 state 中记录的用户选择，切换参数后小图与叠加标注即时更新
                    selected_label = (
                        state.sweep_selected_param if state.sweep_selected_param in labels else default_label
                    )
                    selected_param = ui.select(
                        labels,
                        value=selected_label,
                        label="扫描参数",
                        on_change=lambda event: on_select_sweep_param(str(event.value or "")),
                    ).props("outlined dense")
                    with ui.element("div").classes("sweep-canvas-frame"):
                        initial_chart = render_sweep_runs_chart_html(state.sweep_runs, selected_label)
                        chart_box = ui.html(initial_chart).classes("sweep-chart")
                    # 成功文案由 state 携带并在 refresh 后于此渲染；失败文案仍走 status.set_text
                    status = ui.label(state.sweep_status_text).classes("dock-status")

                    def _run_sweep() -> None:
                        chosen = next((option for option in options if option["label"] == selected_param.value), None)
                        if chosen is None:
                            status.set_text("没有匹配的扫描参数。")
                            return
                        current = float(chosen["current"])
                        start, end = _sweep_bounds(current)

                        def graph_factory():
                            graph = _build_dual_pinion_graph_structure()
                            _set_static_inputs(graph, state.dual_input_data)
                            return graph

                        watch_items = list(state.watch_state.items) or _default_sweep_watch_items()
                        config = SweepConfig(
                            target_block=chosen["block_id"],
                            target_param=chosen["param"],
                            start=start,
                            end=end,
                            steps=7,
                            watch_items=watch_items,
                        )
                        df, status_text = _run_sweep_safely(graph_factory, config, chosen["label"])
                        if df is not None:
                            # 编号由 on_add_sweep_run 用会话单调序号统一赋予，此处仅占位
                            run = SweepRun(
                                id=uuid4().hex,
                                target_block=chosen["block_id"],
                                target_param=chosen["param"],
                                param_path=chosen["label"],
                                label=chosen["label"],
                                df=df,
                            )
                            on_add_sweep_run(run)
                            return
                        status.set_text(status_text)

                    ui.button("执行扫描", on_click=_run_sweep).props("dense size=sm color=red-8")
                    visible_runs = [run for run in state.sweep_runs if run.visible]

                    def _download_sweep_csv() -> None:
                        ui.download(sweep_runs_to_csv(state.sweep_runs).encode("utf-8"), "sweep-runs.csv")
                        status.set_text("已生成 sweep-runs.csv。")

                    csv_props = "outline dense size=sm color=grey-8"
                    if not visible_runs:
                        csv_props += " disable"
                    ui.button("导出扫描 CSV", on_click=_download_sweep_csv).props(csv_props)
                    if state.sweep_runs:
                        ui.html('<div class="subgroup-title">扫描记录</div>')
                        for run in state.sweep_runs:
                            is_overlayable = run.param_path == selected_label
                            row_class = "sweep-run-row" if is_overlayable else "sweep-run-row text-grey-5"
                            with ui.element("div").classes(row_class):
                                ui.checkbox(
                                    run.label,
                                    value=run.visible,
                                    on_change=lambda event, run_id=run.id: on_set_sweep_run_visible(
                                        run_id, bool(event.value)
                                    ),
                                ).props("dense")
                                if not is_overlayable:
                                    ui.label("x 参数不同，不可叠加").classes("text-xs text-grey-6")
                                ui.button(
                                    "删除",
                                    on_click=lambda _event, run_id=run.id: on_delete_sweep_run(run_id),
                                ).props("flat dense size=sm color=grey-8")

            with ui.element("div").classes("dock-panel").props("data-dock-panel=cases"):
                ui.html('<div class="subgroup-title">Cases</div>')
                case_name = ui.input(label="工况名称").props("outlined dense")

                # 同名工况覆盖确认，风格对齐「载入模型覆盖确认」对话框
                pending_case: dict[str, str] = {}

                def _apply_pending_case() -> None:
                    name = pending_case.pop("name", None)
                    case_overwrite_dialog.close()
                    if name is not None:
                        on_save_case(name)

                with ui.dialog() as case_overwrite_dialog, ui.card():
                    ui.label("同名工况已存在，覆盖将替换原有快照，是否继续？")
                    with ui.row():
                        ui.button("取消", on_click=case_overwrite_dialog.close).props("outline dense color=grey-8")
                        ui.button("覆盖保存", on_click=_apply_pending_case).props("dense color=red-8")

                def _on_save_case_click() -> None:
                    name = str(case_name.value or "").strip()
                    if not name:
                        return
                    if name in state.cases:
                        # 已有同名工况：先确认再覆盖，避免静默替换
                        pending_case["name"] = name
                        case_overwrite_dialog.open()
                    else:
                        on_save_case(name)

                ui.button("保存当前工况", on_click=_on_save_case_click).props("dense size=sm color=red-8")
                if not state.cases:
                    ui.html('<div class="dock-status">尚未保存命名工况。</div>')
                else:
                    names = list(state.cases)
                    with ui.element("div").classes("case-list"):
                        for name in names:
                            with ui.element("div").classes("case-row"):
                                marker = " · 当前" if state.active_case_name == name else ""
                                ui.label(f"{name}{marker}").classes("case-name")
                                ui.button("载入", on_click=lambda _, item=name: on_load_case(item)).props(
                                    "flat dense size=sm color=grey-8"
                                )
                                ui.button("删除", on_click=lambda _, item=name: on_delete_case(item)).props(
                                    "flat dense size=sm color=red-8"
                                )
                    if state.compare is None:
                        default_a = names[0]
                        default_b = names[1] if len(names) > 1 else names[0]
                        selected_a = ui.select(names, value=default_a, label="A 工况").props("outlined dense")
                        selected_b = ui.select(names, value=default_b, label="B 工况").props("outlined dense")
                        compare_props = "dense size=sm color=red-8"
                        if len(names) < 2:
                            compare_props += " disable"
                        ui.button(
                            "进入对比",
                            on_click=lambda: on_enter_compare(selected_a.value, selected_b.value),
                        ).props(compare_props)
                    else:
                        ui.html(
                            f'<div class="dock-status">对比中：{escape(state.compare.case_a)} vs '
                            f'{escape(state.compare.case_b)}</div>'
                        )
                        ui.button("退出对比", on_click=on_exit_compare).props("dense size=sm color=grey-8")

            with ui.element("div").classes("dock-panel").props("data-dock-panel=diagnostics"):
                ui.html('<div class="subgroup-title">Diagnostics</div>')
                if not diagnostics:
                    ui.html('<div class="dock-status">当前结果没有诊断条目。</div>')
                else:
                    for entry in diagnostics:
                        row_class = "diagnostic-row diagnostic-error" if entry.severity == "error" else "diagnostic-row"
                        with ui.element("div").classes(row_class):
                            ui.html(
                                f'<span class="diagnostic-block">{escape(entry.block_title)}</span>'
                                f'<span class="diagnostic-source">{escape(entry.source_label)}</span>'
                                f'<span class="diagnostic-message">{escape(entry.message)}</span>'
                            )
                            if entry.block_id:
                                ui.button(
                                    "定位",
                                    on_click=lambda _event, block_id=entry.block_id: on_select_block(block_id),
                                ).props("flat dense size=sm color=grey-8")

            with ui.element("div").classes("dock-panel").props("data-dock-panel=export"):
                ui.html('<div class="subgroup-title">Export</div>')
                status = ui.label("").classes("dock-status")

                def _export_payload() -> tuple[str, BlockResult | None, dict[str, dict[str, object]]]:
                    block_id = state.selection.selected_block_id or ""
                    if state.dual_result is None or not block_id:
                        status.set_text("请先选择一个可导出的模块。")
                        return block_id, None, {}
                    export_block_id = BEARING_WATCH_MAP.get(block_id, (block_id, ""))[0]
                    results = build_dual_pinion_block_results(state.dual_input_data, state.dual_result)
                    result = results.get(export_block_id)
                    if result is None:
                        status.set_text(f"{block_id} 没有可导出的计算结果。")
                        return export_block_id, None, {}
                    graph = _build_dual_pinion_graph_structure()
                    static_inputs = build_dual_pinion_static_inputs(state.dual_input_data)
                    input_info = _build_block_input_info_from_graph(
                        export_block_id,
                        graph,
                        results,
                        static_inputs,
                    )
                    return export_block_id, result, input_info

                def _download_markdown() -> None:
                    block_id, result, input_info = _export_payload()
                    if result is None:
                        return
                    ui.download(
                        export_block_markdown(block_id, result, input_info).encode("utf-8"),
                        f"{block_id}.md",
                    )
                    status.set_text(f"已生成 {block_id}.md。")

                def _download_json() -> None:
                    block_id, result, input_info = _export_payload()
                    if result is None:
                        return
                    ui.download(
                        export_block_json(block_id, result, input_info).encode("utf-8"),
                        f"{block_id}.json",
                    )
                    status.set_text(f"已生成 {block_id}.json。")

                def _download_watch_csv() -> None:
                    ui.download(
                        export_watch_csv(state.watch_state.current_values).encode("utf-8"),
                        "watch.csv",
                    )
                    status.set_text("已生成 watch.csv。")

                def _download_topology_svg() -> None:
                    values = (
                        build_dual_topology_block_values(state.dual_result)
                        if state.dual_result is not None
                        else {}
                    )
                    flags = (
                        build_block_warning_flags(state.dual_input_data, state.dual_result)
                        if state.dual_result is not None
                        else {}
                    )
                    svg = export_topology_svg(
                        get_dual_pinion_scene(),
                        values,
                        flags,
                        build_bearing_fix_flags(state.dual_input_data),
                    )
                    ui.download(svg.encode("utf-8"), "eps-topology.svg")
                    status.set_text("已生成 eps-topology.svg。")

                def _download_model() -> None:
                    active_name = state.active_case_name or "当前"
                    try:
                        payload = dump_model(state.cases, state.form_data, active_name)
                    except ModelFileError as exc:
                        status.set_text(f"模型保存失败：{exc}")
                        return
                    except ValueError as exc:
                        # 兜底：dump_model 内 json.dumps(allow_nan=False) 遇 NaN/Inf 抛裸 ValueError
                        status.set_text(f"模型保存失败：存在非法数值（NaN/Inf），无法导出（{exc}）")
                        return
                    ui.download(payload.encode("utf-8"), "epsloadpath.epsmodel")
                    status.set_text("已生成 epsloadpath.epsmodel。")

                pending_model: dict[str, tuple[dict[str, dict[str, Any]], str]] = {}

                def _apply_pending_model() -> None:
                    payload = pending_model.pop("payload", None)
                    overwrite_dialog.close()
                    if payload is not None:
                        on_import_model(*payload)

                with ui.dialog() as overwrite_dialog, ui.card():
                    ui.label("载入模型将覆盖当前会话中的工况和当前工作副本，是否继续？")
                    with ui.row():
                        ui.button("取消", on_click=overwrite_dialog.close).props("outline dense color=grey-8")
                        ui.button("覆盖载入", on_click=_apply_pending_model).props("dense color=red-8")

                async def _on_model_upload(event: Any) -> None:
                    try:
                        cases, active_case = load_model(await event.file.text("utf-8"))
                    except (ModelFileError, UnicodeDecodeError) as exc:
                        on_model_error(str(exc))
                        return
                    if state.cases:
                        pending_model["payload"] = (cases, active_case)
                        overwrite_dialog.open()
                    else:
                        on_import_model(cases, active_case)

                with ui.element("div").classes("dock-actions"):
                    ui.button("导出 Markdown", on_click=_download_markdown).props("outline dense size=sm color=grey-8")
                    ui.button("导出 JSON", on_click=_download_json).props("outline dense size=sm color=grey-8")
                    watch_csv_props = "outline dense size=sm color=grey-8"
                    if _watch_export_disabled(state.watch_state):
                        watch_csv_props += " disable"
                    ui.button("导出 Watch CSV", on_click=_download_watch_csv).props(watch_csv_props)
                    ui.button("导出拓扑 SVG", on_click=_download_topology_svg).props(
                        "outline dense size=sm color=grey-8"
                    )
                    ui.button("保存模型 .epsmodel", on_click=_download_model).props(
                        "outline dense size=sm color=grey-8"
                    )
                ui.upload(
                    label="载入模型 .epsmodel",
                    on_upload=_on_model_upload,
                    max_files=1,
                    auto_upload=True,
                ).props("accept=.epsmodel").classes("model-upload")


def _sweep_bounds(current: float) -> tuple[float, float]:
    """按当前值生成稳定的扫描范围。"""
    if current == 0.0:
        return -1.0, 1.0
    span = abs(current) * 0.5
    return current - span, current + span


def _run_sweep_safely(
    graph_factory: Callable[[], Any],
    config: SweepConfig,
    label: str,
) -> tuple[Any | None, str]:
    """执行扫描并捕获失败，返回 DataFrame 与状态文案。"""
    try:
        df = execute_sweep(graph_factory, config)
    except Exception as exc:  # noqa: BLE001 UI 回调内需要把求解失败降级为状态文案。
        return None, f"扫描失败：{exc}"
    return df, f"已完成 {label} 扫描，共 {len(df)} 点。"


def _watch_export_disabled(watch_state: WatchPanelState) -> bool:
    """无 Pin 项时禁用 Watch CSV 导出。"""
    return not watch_state.items


def _default_sweep_watch_items() -> list[WatchItem]:
    """没有 Pin 项时提供默认扫描观测点，保证执行后有曲线。"""
    return [
        WatchItem("motor", "output_torque_Nm", None, "motor.output_torque_Nm"),
        WatchItem("worm_mesh", "output_torque_Nm", None, "worm_mesh.output_torque_Nm"),
        WatchItem("rack", "net_travel_force_N", None, "rack.net_travel_force_N"),
    ]


def _parse_tree_event_block_id(args: Any) -> str:
    """解析模块树桥接事件中的 block_id。"""
    if not isinstance(args, dict):
        return ""
    payload = args.get("detail", args)
    if not isinstance(payload, dict):
        return ""
    block_id = payload.get("blockId", "")
    return block_id if isinstance(block_id, str) else ""


def _parse_dock_unpin_label(args: Any) -> str:
    """解析 dock 取消固定事件中的 Watch 标签。"""
    if not isinstance(args, dict):
        return ""
    payload = args.get("detail", args)
    if not isinstance(payload, dict):
        return ""
    label = payload.get("label", "")
    return label if isinstance(label, str) else ""


def _render_selected_input_group(
    ui: Any,
    state: WorkbenchState,
    on_recalculate: Callable[[], None],
    on_select_group: Callable[[str], None],
) -> None:
    """只渲染当前选中 block 对应的一组输入。"""
    del on_recalculate
    block_id = state.selection.selected_block_id
    group_key = form_group_for_block(block_id) if block_id is not None else None
    form_data = state.form_data
    extras_data = form_data["dual_extras"]

    if group_key is None:
        ui.html('<div class="dock-placeholder">从模块树或拓扑中选择一个模块后，这里显示对应输入。</div>')
        return
    if group_key == "worm_mesh":
        _render_mesh_form_group(
            ui,
            "worm_mesh",
            "蜗杆蜗轮啮合",
            form_data["worm_mesh"],
            group_class=form_group_state_class(state, "worm_mesh"),
            on_select_group=on_select_group,
        )
        return
    if group_key == "helical_mesh":
        _render_mesh_form_group(
            ui,
            "helical_mesh",
            "齿轮齿条啮合",
            form_data["helical_mesh"],
            group_class=form_group_state_class(state, "helical_mesh"),
            on_select_group=on_select_group,
        )
        return
    if group_key == "worm_support":
        _render_support_form_group(
            ui,
            "worm_support",
            "蜗杆轴支承",
            form_data["worm_support"],
            group_class=form_group_state_class(state, "worm_support"),
            on_select_group=on_select_group,
        )
        return
    if group_key == "wheel_support":
        _render_support_form_group(
            ui,
            "wheel_support",
            "蜗轮轴支承",
            form_data["wheel_support"],
            group_class=form_group_state_class(state, "wheel_support"),
            on_select_group=on_select_group,
        )
        return
    if group_key == "dual_extras.driver_input_torque_Nm":
        with ui.element("div").classes(f"form-group {form_group_state_class(state, group_key)}".strip()):
            _render_group_title(ui, "驾驶员输入", group_key, on_select_group)
            _render_number_field(
                ui,
                "Driver torque [Nm]",
                extras_data,
                ("driver_input_torque_Nm",),
                extras_data["driver_input_torque_Nm"],
            )
        return
    if group_key == "dual_extras.input_pinion_support":
        _render_support_form_group(
            ui,
            group_key,
            "输入小齿轮支承",
            extras_data["input_pinion_support"],
            group_class=form_group_state_class(state, group_key),
            on_select_group=on_select_group,
        )
        return
    if group_key == "dual_extras.rack":
        rack = extras_data["rack"]
        with ui.element("div").classes(f"form-group {form_group_state_class(state, group_key)}".strip()):
            _render_group_title(ui, "齿条支承", group_key, on_select_group)
            _render_number_field(ui, "Rack support 1 [mm]", rack, ("support_1_position_u_mm",), rack["support_1_position_u_mm"])
            _render_number_field(ui, "Rack support 2 [mm]", rack, ("support_2_position_u_mm",), rack["support_2_position_u_mm"])
            _render_number_field(ui, "Tie rod split [-]", rack, ("tie_rod_split",), rack["tie_rod_split"])
        return

    ui.html(f'<div class="dock-placeholder">当前模块暂未映射输入组：{escape(group_key)}</div>')


def _render_detail_column(
    ui: Any,
    state: WorkbenchState,
    detail_model: DetailModel | None,
    summary: list[SummaryEntry],
    compare_summary: tuple[list[SummaryEntry], list[SummaryEntry]] | None,
    on_pin: Callable[[WatchItem], None],
    on_select_block: Callable[[str], None],
) -> None:
    """渲染三栏右侧只读详情/摘要。"""
    with ui.element("div").classes("workbench-column detail-card col-right"):
        if detail_model is None:
            ui.html('<div class="section-title">Summary</div>')
            if compare_summary is not None:
                summary_a, summary_b = compare_summary
                ui.html('<div class="compare-summary-head"><span>A</span><span>当前实时 B</span></div>')
                for entry_a, entry_b in zip(summary_a, summary_b, strict=True):
                    with ui.element("div").classes("summary-card").on(
                        "click",
                        lambda _event, block_id=entry_b.block_id: on_select_block(block_id),
                    ):
                        ui.html(
                            f'<div class="group-title">{escape(entry_b.title)}</div>'
                            '<div class="kv-grid">'
                            f'<div class="kv-value">A · {entry_a.headline_value:,.2f} '
                            f'{escape(entry_a.headline_unit)}</div>'
                            f'<div class="kv-value">B · {entry_b.headline_value:,.2f} '
                            f'{escape(entry_b.headline_unit)}</div>'
                            "</div>"
                        )
                return
            for entry in summary:
                with ui.element("div").classes("summary-card").on(
                    "click",
                    lambda _event, block_id=entry.block_id: on_select_block(block_id),
                ):
                    warning = '<span style="color:#d4a843;">●</span>' if entry.has_warning else ""
                    ui.html(
                        f'<div class="group-title">{escape(entry.title)} {warning}</div>'
                        f'<div class="kv-value">{escape(entry.headline_label)}: '
                        f"{entry.headline_value:,.2f} {escape(entry.headline_unit)}</div>"
                    )
        else:
            ui.html(f'<div class="section-title">{escape(detail_model.title)}</div>')
            for metric in detail_model.key_metrics:
                with ui.element("div").classes("popup-row"):
                    title = (
                        ' title="x=轴向 / y=切向 / z=径向（该轴局部系）"'
                        if metric.label in {"Fx", "Fy", "Fz"}
                        else ""
                    )
                    ui.html(f'<div class="popup-label"{title}>{escape(metric.label)}</div>')
                    ui.html(
                        f'<div class="popup-value">{metric.raw_value:,.2f} '
                        f'<span style="color:#888;font-size:10px;">{escape(metric.unit)}</span></div>'
                    )
                    if metric.watch_item is not None:
                        ui.button(
                            "Pin",
                            on_click=lambda _event, item=metric.watch_item: on_pin(item),
                        ).props("outline dense size=sm color=red-8")
            if detail_model.source_note:
                ui.html(f'<div class="detail-section">{escape(detail_model.source_note)}</div>')
            if detail_model.content is None and detail_model.frame_note:
                ui.html(f'<div class="detail-frame-note">{escape(detail_model.frame_note)}</div>')
            if detail_model.content is None and detail_model.output_rows:
                _render_detail_output_rows(ui, detail_model.output_rows, on_pin)
            if detail_model.check_warnings:
                warnings_html = "".join(
                    f"<li>{escape(warning)}</li>" for warning in detail_model.check_warnings
                )
                ui.html(f'<div class="error-banner"><ul>{warnings_html}</ul></div>')
            if detail_model.content is not None:
                _render_detail_content_sections(ui, detail_model, on_pin)


def _render_detail_content_sections(
    ui: Any,
    detail_model: DetailModel,
    on_pin: Callable[[WatchItem], None],
) -> None:
    """把 DrawerContent 渲染为右栏只读标签页。"""
    assert detail_model.content is not None
    ui.html(
        '<div class="right-tabs-card">'
        '<div class="rt-tabs">'
        '<button data-rt-tab="out" class="rt-tab active" type="button">输出结果</button>'
        '<button data-rt-tab="trace" class="rt-tab" type="button">公式代入</button>'
        '<button data-rt-tab="checks" class="rt-tab" type="button">校核报警</button>'
        "</div>"
        "</div>"
    )
    with ui.element("div").classes("rt-panel active").props("data-rt-panel=out"):
        if detail_model.frame_note:
            ui.html(f'<div class="detail-frame-note">{escape(detail_model.frame_note)}</div>')
        if detail_model.output_rows:
            _render_detail_output_rows(ui, detail_model.output_rows, on_pin)
        else:
            ui.html(detail_model.content.output_html)
    with ui.element("div").classes("rt-panel").props("data-rt-panel=trace"):
        ui.html(detail_model.content.trace_html)
    with ui.element("div").classes("rt-panel").props("data-rt-panel=checks"):
        ui.html(detail_model.content.checks_html)
        if detail_model.check_warnings:
            warnings_html = "".join(
                f"<li>{escape(warning)}</li>" for warning in detail_model.check_warnings
            )
            ui.html(f'<div class="error-banner"><ul>{warnings_html}</ul></div>')


def _render_detail_output_rows(
    ui: Any,
    rows: list[DrawerOutputRow],
    on_pin: Callable[[WatchItem], None],
) -> None:
    """用 NiceGUI 原生按钮渲染输出行，确保 Pin 回调真实接线。"""
    for row in rows:
        with ui.element("div").classes("popup-row detail-output-row"):
            title = (
                ' title="x=轴向 / y=切向 / z=径向（该轴局部系）"'
                if row.label in {"Fx", "Fy", "Fz"}
                else ""
            )
            ui.html(f'<div class="popup-label"{title}>{escape(row.label)}</div>')
            ui.html(f'<div class="popup-value">{escape(row.value_text)}</div>')
            if row.watch_item is not None:
                ui.button(
                    "Pin",
                    on_click=lambda _event, item=row.watch_item: on_pin(item),
                ).props("outline dense size=sm color=red-8")


def _render_watch_panel(ui: Any, state: WatchPanelState, on_unpin: Callable[[str], None]) -> None:
    with ui.element("div").classes("watch-panel"):
        ui.html('<div class="watch-header">WATCH PANEL</div>')
        if not state.items:
            ui.label("暂无监视项。点击任意数值旁的 PIN 添加。").classes("text-sm text-grey-6")
            return
        chip_html = ['<div class="watch-list">']
        for item in state.items:
            value_text = format_watch_value(state.current_values.get(item.label, float("nan")))
            chip_html.append(
                '<div class="watch-chip">'
                f'<div class="watch-chip-label">{escape(item.label)}</div>'
                f'<div class="watch-chip-value">{escape(value_text)}</div>'
                f'<button class="watch-unpin" data-watch-unpin="{escape(item.label)}" type="button">Unpin</button>'
                "</div>"
            )
        chip_html.append("</div>")
        ui.html("".join(chip_html))
        bridge = ui.element("div").style("display:none")
        bridge.on("dock_unpin_event", lambda e: on_unpin(_parse_dock_unpin_label(e.args)), ["detail"])
        ui.run_javascript(get_dock_unpin_bind_js(bridge.id))


def _render_hero(ui: Any, state: WorkbenchState, on_reset: Any, on_recalculate: Any) -> None:
    with ui.element("div").classes("hero-bar"):
        ui.html('<div class="hero-bar-title">EPS Stage1 工作台</div>')
        with ui.element("div").classes("hero-bar-status-row"):
            ui.html(f'<div class="status-chip">{escape(status_chip_text(state))}</div>')
            if state.compare is not None:
                ui.html(
                    f'<div class="status-chip">对比中：{escape(state.compare.case_a)} vs '
                    f'{escape(state.compare.case_b)}</div>'
                )
            ui.button("恢复示例参数", on_click=on_reset).props("outline dense color=grey-8 size=sm")
            ui.button("重新计算", on_click=on_recalculate).props("unelevated dense color=red-8 size=sm")

def _render_form_panel(
    ui: Any,
    state: WorkbenchState,
    on_recalculate: Any,
    *,
    on_select_group: Callable[[str], None] | None = None,
) -> None:
    form_data = state.form_data
    del on_recalculate
    with ui.element("div").classes("form-horizontal"):
        _render_mesh_form_group(
            ui,
            "worm_mesh",
            "蜗杆蜗轮啮合",
            form_data["worm_mesh"],
            group_class=form_group_state_class(state, "worm_mesh"),
            on_select_group=on_select_group,
        )
        _render_mesh_form_group(
            ui,
            "helical_mesh",
            "斜齿轮齿条啮合",
            form_data["helical_mesh"],
            group_class=form_group_state_class(state, "helical_mesh"),
            on_select_group=on_select_group,
        )
        _render_support_form_group(
            ui,
            "worm_support",
            "蜗杆轴支承",
            form_data["worm_support"],
            group_class=form_group_state_class(state, "worm_support"),
            on_select_group=on_select_group,
        )
        _render_support_form_group(
            ui,
            "wheel_support",
            "蜗轮轴支承",
            form_data["wheel_support"],
            group_class=form_group_state_class(state, "wheel_support"),
            on_select_group=on_select_group,
        )


def _render_dual_extras_form_group(
    ui: Any,
    state: WorkbenchState,
    extras_data: dict[str, Any],
    on_select_group: Callable[[str], None],
) -> None:
    """渲染双小齿轮补充输入。"""
    group_classes = " ".join(
        filter(
            None,
            [
                form_group_state_class(state, "dual_extras.driver_input_torque_Nm"),
                form_group_state_class(state, "dual_extras.input_pinion_support"),
                form_group_state_class(state, "dual_extras.rack"),
            ],
        )
    )
    with ui.element("div").classes(f"form-group {group_classes}".strip()):
        _render_group_title(ui, "驾驶员输入", "dual_extras.driver_input_torque_Nm", on_select_group)
        _render_number_field(
            ui,
            "Driver torque [Nm]",
            extras_data,
            ("driver_input_torque_Nm",),
            extras_data["driver_input_torque_Nm"],
        )

        _render_group_title(ui, "小齿轮位置（输入+助力两路）", "helical_mesh", on_select_group)
        _render_number_field(
            ui,
            "Input rack U [mm]",
            extras_data,
            ("input_pinion_rack_u_mm",),
            extras_data["input_pinion_rack_u_mm"],
        )
        _render_number_field(
            ui,
            "Assist rack U [mm]",
            extras_data,
            ("assist_pinion_rack_u_mm",),
            extras_data["assist_pinion_rack_u_mm"],
        )

        _render_group_title(ui, "输入小齿轮支承", "dual_extras.input_pinion_support", on_select_group)
        support = extras_data["input_pinion_support"]
        ui.html(
            '<div class="kv-label">默认支承</div>'
            f'<div class="kv-value">{escape(str(support["left_bearing"]["name"]))} / '
            f'{escape(str(support["right_bearing"]["name"]))} · {escape(str(support["arrangement"]))}</div>'
        )

        _render_group_title(ui, "齿条支承", "dual_extras.rack", on_select_group)
        rack = extras_data["rack"]
        _render_number_field(
            ui,
            "Rack support 1 [mm]",
            rack,
            ("support_1_position_u_mm",),
            rack["support_1_position_u_mm"],
        )
        _render_number_field(
            ui,
            "Rack support 2 [mm]",
            rack,
            ("support_2_position_u_mm",),
            rack["support_2_position_u_mm"],
        )
        _render_number_field(ui, "Tie rod split [-]", rack, ("tie_rod_split",), rack["tie_rod_split"])


def _render_mesh_form_group(
    ui: Any,
    key: str,
    title: str,
    values: dict[str, Any],
    *,
    group_class: str = "",
    on_select_group: Callable[[str], None] | None = None,
) -> None:
    with ui.element("div").classes(f"form-group {group_class}".strip()):
        _render_group_title(ui, title, key, on_select_group)
        for field_name, value in values.items():
            _render_number_field(
                ui,
                label=field_name,
                form_data=values,
                path=(field_name,),
                value=value,
            )


def _render_support_form_group(
    ui: Any,
    key: str,
    title: str,
    values: dict[str, Any],
    *,
    group_class: str = "",
    on_select_group: Callable[[str], None] | None = None,
) -> None:
    with ui.element("div").classes(f"form-group {group_class}".strip()):
        _render_group_title(ui, title, key, on_select_group)
        ui.html('<div class="subgroup-title">left bearing</div>')
        _render_text_field(ui, "name", values["left_bearing"], ("name",), values["left_bearing"]["name"])
        _render_optional_text_field(
            ui,
            "designation",
            values["left_bearing"],
            ("designation",),
            values["left_bearing"].get("designation"),
        )
        _render_number_field(
            ui,
            "position_x_mm",
            values["left_bearing"],
            ("position_x_mm",),
            values["left_bearing"]["position_x_mm"],
        )
        ui.html('<div class="subgroup-title">right bearing</div>')
        _render_text_field(ui, "name", values["right_bearing"], ("name",), values["right_bearing"]["name"])
        _render_optional_text_field(
            ui,
            "designation",
            values["right_bearing"],
            ("designation",),
            values["right_bearing"].get("designation"),
        )
        _render_number_field(
            ui,
            "position_x_mm",
            values["right_bearing"],
            ("position_x_mm",),
            values["right_bearing"]["position_x_mm"],
        )
        ui.html('<div class="subgroup-title">arrangement</div>')
        ui.select(
            label="arrangement",
            options=[arrangement.value for arrangement in SupportArrangement],
            value=values["arrangement"],
            on_change=lambda event: _set_nested_value(values, ("arrangement",), event.value),
        ).props("outlined dense").classes("w-full")


def _render_group_title(
    ui: Any,
    title: str,
    group_key: str,
    on_select_group: Callable[[str], None] | None,
) -> None:
    """渲染可联动拓扑高亮的表单组标题。"""
    if on_select_group is None:
        ui.html(f'<div class="group-title">{title}</div>')
        return
    with ui.element("div").classes("group-title group-title-clickable").on(
        "click",
        lambda _event, key=group_key: on_select_group(key),
    ):
        ui.html(title)


def _render_number_field(
    ui: Any,
    label: str,
    form_data: dict[str, Any],
    path: Sequence[str],
    value: Any,
) -> None:
    ui.number(
        label=label,
        value=value,
        on_change=lambda event, current_path=tuple(path): _set_nested_value(form_data, current_path, event.value),
    ).props("outlined dense").classes("w-full")


def _render_text_field(
    ui: Any,
    label: str,
    form_data: dict[str, Any],
    path: Sequence[str],
    value: str,
) -> None:
    ui.input(
        label=label,
        value=value,
        on_change=lambda event, current_path=tuple(path): _set_nested_value(form_data, current_path, event.value),
    ).props("outlined dense").classes("w-full")


def _render_optional_text_field(
    ui: Any,
    label: str,
    form_data: dict[str, Any],
    path: Sequence[str],
    value: str | None,
) -> None:
    """渲染空值映射为 ``None`` 的可选文本字段。"""
    ui.input(
        label=label,
        value=value or "",
        on_change=lambda event, current_path=tuple(path): _set_nested_value(
            form_data,
            current_path,
            str(event.value).strip() or None,
        ),
    ).props("outlined dense").classes("w-full")


def _serialize_input(input_data: Stage1Input) -> dict[str, Any]:
    return input_data.model_dump(mode="json")


def _set_nested_value(container: dict[str, Any], path: Sequence[str], value: Any) -> None:
    current: dict[str, Any] = container
    for key in path[:-1]:
        current = current[key]
    current[path[-1]] = value


def _format_validation_error(exc: ValidationError) -> str:
    return "\n".join(
        f"{'.'.join(str(item) for item in error['loc'])}: {error['msg']}"
        for error in exc.errors()
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()
