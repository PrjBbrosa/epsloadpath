"""工作台布局 HTML 与客户端视图态脚本。"""

from __future__ import annotations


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


def get_module_tree_bind_js(bridge_element_id: int) -> str:
    """返回左栏模块树点击桥接脚本。"""
    return f"""
(function() {{
  var root = document.querySelector('.module-tree');
  if (!root) return;
  root.dataset.treeBridgeId = '{bridge_element_id}';
  if (document.body.dataset.epsModuleTreeBound === '1') return;
  document.body.dataset.epsModuleTreeBound = '1';
  document.addEventListener('click', function(event) {{
    var item = event.target.closest('.module-tree [data-tree-block]');
    if (!item) return;
    var owner = item.closest('.module-tree');
    var bridgeId = owner && owner.dataset.treeBridgeId;
    var bridge = bridgeId ? getHtmlElement(Number(bridgeId)) : null;
    if (!bridge) {{ console.warn('module tree bridge not found'); return; }}
    bridge.dispatchEvent(new CustomEvent('tree_select_event', {{
      detail: {{ blockId: item.getAttribute('data-tree-block') }},
      bubbles: true
    }}));
  }});
}})();
"""


def get_dock_unpin_bind_js(bridge_element_id: int) -> str:
    """返回 dock 中 Watch 取消固定的桥接脚本。"""
    return f"""
(function() {{
  var root = document.querySelector('.workbench-dock');
  if (!root) return;
  root.dataset.dockUnpinBridgeId = '{bridge_element_id}';
  if (document.body.dataset.epsDockUnpinBound === '1') return;
  document.body.dataset.epsDockUnpinBound = '1';
  document.addEventListener('click', function(event) {{
    var button = event.target.closest('.workbench-dock [data-watch-unpin]');
    if (!button) return;
    var owner = button.closest('.workbench-dock');
    var bridgeId = owner && owner.dataset.dockUnpinBridgeId;
    var bridge = bridgeId ? getHtmlElement(Number(bridgeId)) : null;
    if (!bridge) {{ console.warn('dock unpin bridge not found'); return; }}
    bridge.dispatchEvent(new CustomEvent('dock_unpin_event', {{
      detail: {{ label: button.getAttribute('data-watch-unpin') }},
      bubbles: true
    }}));
  }});
}})();
"""


def get_form_commit_bind_js(bridge_element_id: int) -> str:
    """返回左栏输入提交（blur/Enter）与脏状态即时反馈的桥接脚本。

    逐键只做纯 JS 置灰（避免服务端 refresh 摧毁输入焦点），
    提交事件才回到服务端触发重算。

    竞态修复（P2-1）：当输入框因点击操作按钮（``.q-btn``）而失焦时，
    focusout 不再触发服务端 form_commit 重算，避免 refresh 整树替换 DOM
    抢在按钮 click 之前把按钮 detach 掉导致点击丢失。此时按钮自身的服务端
    动作（恢复示例/重新计算/保存工况等）会读取 ``state.form_data``（由逐键
    ``on_change`` 保持实时）并自带 refresh，无需再由 focusout 触发一次重算。
    使用 ``relatedTarget`` 判定焦点去向，并以“近期按钮 pointerdown 时间戳”
    兜底（覆盖点击按钮不置焦的浏览器场景）。
    """
    return f"""
(function() {{
  var panel = document.querySelector('.selected-input-panel');
  if (!panel) return;
  panel.dataset.commitBridgeId = '{bridge_element_id}';
  if (document.body.dataset.epsFormCommitBound === '1') return;
  document.body.dataset.epsFormCommitBound = '1';
  var lastButtonPointerDownAt = -1e9;
  function inPanel(target) {{
    return Boolean(target && target.closest && target.closest('.selected-input-panel'));
  }}
  function isActionButton(target) {{
    return Boolean(target && target.closest && target.closest('.q-btn'));
  }}
  function emitCommit(target) {{
    var owner = target.closest('.selected-input-panel');
    var bridgeId = owner && owner.dataset.commitBridgeId;
    var bridge = bridgeId ? getHtmlElement(Number(bridgeId)) : null;
    if (!bridge) {{ console.warn('form commit bridge not found'); return; }}
    bridge.dispatchEvent(new CustomEvent('form_commit_event', {{ detail: {{}}, bubbles: true }}));
  }}
  document.addEventListener('pointerdown', function(event) {{
    if (isActionButton(event.target)) {{
      lastButtonPointerDownAt = event.timeStamp;
    }}
  }}, true);
  document.addEventListener('input', function(event) {{
    if (!inPanel(event.target)) return;
    document.body.classList.add('results-stale');
    document.querySelectorAll('.status-chip').forEach(function(el) {{
      el.textContent = '输入已修改 · 结果待更新';
    }});
  }});
  document.addEventListener('focusout', function(event) {{
    if (!inPanel(event.target)) return;
    // 焦点转向操作按钮：放行按钮 click，不触发 focusout 重算，避免 refresh 摧毁按钮
    if (isActionButton(event.relatedTarget)) return;
    if (event.timeStamp - lastButtonPointerDownAt < 350) return;
    emitCommit(event.target);
  }});
  document.addEventListener('keydown', function(event) {{
    if (event.key !== 'Enter' || !inPanel(event.target)) return;
    emitCommit(event.target);
  }});
}})();
"""


def get_command_palette_js(bridge_element_id: int) -> str:
    """返回命令面板当前 DOM 的过滤、焦点和选择控制器。"""
    return f"""
(function() {{
  var palette = document.getElementById('command-palette');
  if (!palette) return;
  palette.dataset.bridgeId = '{bridge_element_id}';
  var input = palette.querySelector('input');
  var list = palette.querySelector('.palette-list');
  if (!input || !list) return;
  var active = 0;
  function items() {{ return Array.prototype.slice.call(list.querySelectorAll('.palette-item')); }}
  function visible() {{ return items().filter(function(el) {{ return el.style.display !== 'none'; }}); }}
  function highlight() {{
    var candidates = visible();
    items().forEach(function(el) {{ el.classList.remove('active'); }});
    if (!candidates.length) return;
    active = Math.max(0, Math.min(active, candidates.length - 1));
    candidates[active].classList.add('active');
  }}
  function filter() {{
    var query = input.value.toLowerCase();
    items().forEach(function(el) {{
      var haystack = (el.dataset.cn + ' ' + el.dataset.en + ' ' + el.dataset.blockId).toLowerCase();
      el.style.display = haystack.indexOf(query) >= 0 ? '' : 'none';
    }});
    active = 0;
    highlight();
  }}
  function open() {{
    palette.style.display = 'flex';
    input.value = '';
    filter();
    input.focus();
  }}
  function close() {{ palette.style.display = 'none'; }}
  function choose() {{
    var candidates = visible();
    if (!candidates.length) return;
    var blockId = candidates[active].dataset.blockId;
    close();
    if (window.__epsCenterOnNode) window.__epsCenterOnNode(blockId);
    var bridge = getHtmlElement(Number(palette.dataset.bridgeId));
    if (bridge) bridge.dispatchEvent(new CustomEvent('palette_select_event', {{
      detail: {{blockId: blockId}}, bubbles: true
    }}));
  }}
  window.__epsPaletteActions = {{
    isOpen: function() {{ return palette.style.display === 'flex'; }},
    open: open,
    close: close,
    move: function(delta) {{ active += delta; highlight(); }},
    choose: choose
  }};
  if (palette.dataset.epsPaletteBound === '1') return;
  palette.dataset.epsPaletteBound = '1';
  input.addEventListener('input', filter);
  list.addEventListener('click', function(event) {{
    var item = event.target.closest('.palette-item');
    if (!item) return;
    active = visible().indexOf(item);
    choose();
  }});
}})();
"""


def get_viewport_matrix_js() -> str:
    """返回拓扑视口矩阵脚本，管理 ``{k, tx, ty, kFit}`` 状态。"""
    return """
(function() {
  var WORLD_W = 960, WORLD_H = 800, PADDING = 32;
  var area = document.querySelector('.topology-scroll-area');
  var content = document.querySelector('.topology-zoom-content');
  if (!area || !content) return;

  var state = window.__epsViewport;
  if (!state) {
    state = window.__epsViewport = { k: 1, tx: 0, ty: 0, kFit: 1, ready: false };
  }

  function clampK(value) {
    return Math.max(0.35, Math.min(3.0, value));
  }
  function stateIsFinite() {
    return Number.isFinite(state.k) && state.k > 0 &&
      Number.isFinite(state.tx) && Number.isFinite(state.ty) &&
      Number.isFinite(state.kFit) && state.kFit > 0;
  }
  function topologyDetached() {
    // 详图模式（shaft_detail）下 .topology-scroll-area 不在 DOM，旧闭包仍持有
    // 已 detach 的 area（clientWidth=0）。动作执行前实时核对：当前 document
    // 无拓扑区域或本闭包的 area 已脱离文档时一律 no-op，绝不改共享的
    // window.__epsViewport 矩阵，避免返回拓扑后视口与离开时不一致。
    return !document.querySelector('.topology-scroll-area') || !document.body.contains(area);
  }
  function rememberViewportSize() {
    state.viewportWidth = area.clientWidth;
    state.viewportHeight = area.clientHeight;
  }
  function worldCenterFromViewport(width, height) {
    var viewportWidth = Number.isFinite(width) && width > 0 ? width : area.clientWidth;
    var viewportHeight = Number.isFinite(height) && height > 0 ? height : area.clientHeight;
    return {
      x: (viewportWidth / 2 - state.tx) / state.k,
      y: (viewportHeight / 2 - state.ty) / state.k
    };
  }
  function apply() {
    if (!stateIsFinite()) { fitView(); return; }
    content.style.transform =
      'translate(' + state.tx + 'px,' + state.ty + 'px) scale(' + state.k + ')';
    var badge = document.getElementById('topo-zoom-level');
    if (badge) badge.textContent = Math.round(state.k / state.kFit * 100) + '%';
    rememberViewportSize();
  }
  function computeFit() {
    var availW = area.clientWidth - PADDING, availH = area.clientHeight - PADDING;
    if (availW <= 0 || availH <= 0) return null;
    return clampK(Math.min(availW / WORLD_W, availH / WORLD_H));
  }
  function fitView() {
    if (topologyDetached()) return;
    var kFit = computeFit();
    if (kFit === null) return;
    state.kFit = kFit;
    state.k = kFit;
    state.tx = (area.clientWidth - WORLD_W * kFit) / 2;
    state.ty = (area.clientHeight - WORLD_H * kFit) / 2;
    state.centerNodeId = null;
    window.sessionStorage.removeItem('eps.wb.topologyUserPanned');
    apply();
  }
  function zoomAt(px, py, kNew) {
    if (topologyDetached()) return;
    if (!stateIsFinite() || !Number.isFinite(kNew)) { fitView(); return; }
    kNew = clampK(kNew);
    state.tx = px - (kNew / state.k) * (px - state.tx);
    state.ty = py - (kNew / state.k) * (py - state.ty);
    state.k = kNew;
    state.centerNodeId = null;
    apply();
  }
  function centerZoom(factor) {
    zoomAt(area.clientWidth / 2, area.clientHeight / 2, state.k * factor);
  }
  function centerView() {
    if (topologyDetached()) return;
    state.tx = (area.clientWidth - WORLD_W * state.k) / 2;
    state.ty = (area.clientHeight - WORLD_H * state.k) / 2;
    state.centerNodeId = null;
    window.sessionStorage.removeItem('eps.wb.topologyUserPanned');
    apply();
  }
  function isAtFit() {
    return stateIsFinite() &&
      window.sessionStorage.getItem('eps.wb.topologyUserPanned') !== '1' &&
      Math.abs(state.k - state.kFit) < 1e-9;
  }
  function centerNode(nodeId) {
    if (topologyDetached()) return false;
    var element = content.querySelector('[data-node="' + nodeId + '"], [data-block="' + nodeId + '"]');
    if (!element) return false;
    var wx = element.offsetLeft + element.offsetWidth / 2;
    var wy = element.offsetTop + element.offsetHeight / 2;
    state.tx = area.clientWidth / 2 - wx * state.k;
    state.ty = area.clientHeight / 2 - wy * state.k;
    state.centerNodeId = nodeId;
    apply();
    return true;
  }
  function handleResize() {
    if (topologyDetached()) return;
    var wasFit = isAtFit();
    var center = worldCenterFromViewport(state.viewportWidth, state.viewportHeight);
    var nextFit = computeFit();
    if (nextFit === null) return;
    state.kFit = nextFit;
    if (state.centerNodeId) { centerNode(state.centerNodeId); return; }
    if (wasFit) { fitView(); return; }
    state.tx = area.clientWidth / 2 - center.x * state.k;
    state.ty = area.clientHeight / 2 - center.y * state.k;
    apply();
  }

  window.__epsFitTopology = fitView;
  window.__epsCenterOnNode = function(nodeId) {
    centerNode(nodeId);
  };
  window.__epsViewportActions = {
    fit: fitView,
    zoomIn: function() { centerZoom(1.25); },
    zoomOut: function() { centerZoom(1 / 1.25); },
    center: centerView
  };
  window.__epsViewportHandleResize = handleResize;

  // NiceGUI refresh 会替换画布节点：按当前元素实例重复绑定，不能用全局一次性门闩。
  if (area.dataset.epsViewportBound !== '1') {
    area.dataset.epsViewportBound = '1';
    area.addEventListener('wheel', function(event) {
      if (!(event.ctrlKey || event.metaKey)) return;
      event.preventDefault();
      var rect = area.getBoundingClientRect();
      var factor = event.deltaY < 0 ? 1.12 : 1 / 1.12;
      zoomAt(event.clientX - rect.left, event.clientY - rect.top, state.k * factor);
    }, { passive: false });
    area.addEventListener('dblclick', function(event) {
      if (event.target.closest('[data-block]')) return;
      fitView();
    });
    area.addEventListener('pointerdown', function(event) {
      if (event.button !== 0) return;
      if (event.target.closest('button, [data-block], .topology-popup')) return;
      var startX = event.clientX, startY = event.clientY;
      var baseTx = state.tx, baseTy = state.ty;
      area.classList.add('is-panning');
      function move(moveEvent) {
        state.tx = baseTx + (moveEvent.clientX - startX);
        state.ty = baseTy + (moveEvent.clientY - startY);
        state.centerNodeId = null;
        window.sessionStorage.setItem('eps.wb.topologyUserPanned', '1');
        apply();
      }
      function up() {
        area.classList.remove('is-panning');
        window.removeEventListener('pointermove', move);
        window.removeEventListener('pointerup', up);
        window.removeEventListener('pointercancel', up);
      }
      window.addEventListener('pointermove', move);
      window.addEventListener('pointerup', up);
      window.addEventListener('pointercancel', up);
    });
  }

  function bindButton(id, handler) {
    var button = document.getElementById(id);
    if (!button || button.dataset.epsViewportBound === '1') return;
    button.dataset.epsViewportBound = '1';
    button.addEventListener('click', handler);
  }
  bindButton('topo-zoom-in', window.__epsViewportActions.zoomIn);
  bindButton('topo-zoom-out', window.__epsViewportActions.zoomOut);
  bindButton('topo-zoom-reset', fitView);
  bindButton('topo-center', centerView);

  if (!window.__epsViewportResizeBound) {
    window.__epsViewportResizeBound = true;
    window.addEventListener('resize', function() {
      if (window.__epsViewportHandleResize) window.__epsViewportHandleResize();
    });
  }

  window.__epsViewportKeyHandler = function(event) {
    var paletteActions = window.__epsPaletteActions;
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      if (paletteActions) paletteActions.open();
      return;
    }
    if (window.__epsPaletteActions && window.__epsPaletteActions.isOpen()) {
      if (event.key === 'Escape') paletteActions.close();
      else if (event.key === 'ArrowDown') paletteActions.move(1);
      else if (event.key === 'ArrowUp') paletteActions.move(-1);
      else if (event.key === 'Enter') paletteActions.choose();
      if (['Escape', 'ArrowDown', 'ArrowUp', 'Enter'].includes(event.key)) {
        event.preventDefault();
        event.stopPropagation();
      }
      return;
    }
    var tag = event.target && event.target.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' ||
        (event.target && event.target.isContentEditable)) return;
    if ((event.key === 'f' || event.key === 'F') && window.__epsViewportActions) {
      event.preventDefault();
      window.__epsViewportActions.fit();
      return;
    }
    if ((event.key === '+' || event.key === '=') && window.__epsViewportActions) {
      event.preventDefault();
      window.__epsViewportActions.zoomIn();
      return;
    }
    if (event.key === '-' && window.__epsViewportActions) {
      event.preventDefault();
      window.__epsViewportActions.zoomOut();
      return;
    }
    if (event.key === 'Escape') {
      var bridge = document.querySelector('[data-topo-bridge]');
      if (!bridge) return;
      bridge.dispatchEvent(new CustomEvent('block_event', {
        detail: {blockId: '', clickType: 'escape'}, bubbles: true
      }));
    }
  };
  if (!window.__epsViewportKeyBound) {
    window.__epsViewportKeyBound = true;
    document.addEventListener('keydown', function(event) {
      if (window.__epsViewportKeyHandler) window.__epsViewportKeyHandler(event);
    });
  }

  function restoreViewport() {
    if (state.centerNodeId) { centerNode(state.centerNodeId); return; }
    var panned = window.sessionStorage.getItem('eps.wb.topologyUserPanned') === '1';
    if (!state.ready || !stateIsFinite() || (!panned && Math.abs(state.k - state.kFit) < 1e-9)) {
      state.ready = true;
      fitView();
    } else {
      var kFit = computeFit();
      if (kFit !== null) state.kFit = kFit;
      apply();
    }
  }
  restoreViewport();
})();
"""


def get_workbench_layout_js() -> str:
    """返回工作台客户端布局脚本。"""
    return """
(function() {
  document.body.classList.remove('results-stale');
  var storage = window.localStorage;
  var root = document.querySelector('.stage1-shell');
  var cols = document.querySelector('.workbench-cols');

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function numberFromStorage(key, fallback) {
    var raw = storage.getItem(key);
    var parsed = raw === null ? NaN : Number(raw);
    return Number.isFinite(parsed) ? parsed : fallback;
  }

  function activateTab(tabSelector, panelSelector, key) {
    if (!key) return;
    var tab = document.querySelector(tabSelector + '[data-' + (tabSelector.indexOf('dock') >= 0 ? 'dock' : 'rt') + '-tab=\"' + key + '\"]');
    var panel = document.querySelector(panelSelector + '[data-' + (panelSelector.indexOf('dock') >= 0 ? 'dock' : 'rt') + '-panel=\"' + key + '\"]');
    if (!tab || !panel) return;
    document.querySelectorAll(tabSelector).forEach(function(item) {
      item.classList.toggle('active', item === tab);
    });
    document.querySelectorAll(panelSelector).forEach(function(item) {
      item.classList.toggle('active', item === panel);
    });
  }

  function applyStoredLayout() {
    var left = numberFromStorage('eps.wb.colLeft', 300);
    var right = numberFromStorage('eps.wb.colRight', 400);
    document.documentElement.style.setProperty('--col-left-w', clamp(left, 220, 420) + 'px');
    document.documentElement.style.setProperty('--col-right-w', clamp(right, 320, 520) + 'px');
    if (storage.getItem('eps.wb.leftCollapsed') === '1') {
      var leftCol = document.querySelector('.col-left');
      if (leftCol) leftCol.classList.add('collapsed');
    }
    if (storage.getItem('eps.wb.dockCollapsed') === '1') {
      var dock = document.querySelector('.workbench-dock');
      if (dock) dock.classList.add('collapsed');
    }
    activateTab('[data-dock-tab]', '[data-dock-panel]', storage.getItem('eps.wb.dockTab'));
    activateTab('[data-rt-tab]', '[data-rt-panel]', storage.getItem('eps.wb.rightTab'));
  }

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
        setDockHeight(startH + startY - moveEvent.clientY);
      }
      function cleanupDockResize(cleanupEvent) {
        handle.classList.remove('active');
        if (cleanupEvent && handle.hasPointerCapture(cleanupEvent.pointerId)) {
          try {
            handle.releasePointerCapture(cleanupEvent.pointerId);
          } catch (error) {}
        }
        window.removeEventListener('pointermove', move);
        window.removeEventListener('pointerup', cleanupDockResize);
        window.removeEventListener('pointercancel', cleanupDockResize);
        handle.removeEventListener('lostpointercapture', cleanupDockResize);
      }
      window.addEventListener('pointermove', move);
      window.addEventListener('pointerup', cleanupDockResize);
      window.addEventListener('pointercancel', cleanupDockResize);
      handle.addEventListener('lostpointercapture', cleanupDockResize);
    });
  }

  function readTreeGroups() {
    try { return JSON.parse(storage.getItem('eps.wb.treeGroups') || '{}'); }
    catch (_) { return {}; }
  }

  function writeTreeGroups(groups) {
    storage.setItem('eps.wb.treeGroups', JSON.stringify(groups));
  }

  function bindModuleTreeGroups() {
    var groups = readTreeGroups();
    var changed = false;
    document.querySelectorAll('[data-tree-group]').forEach(function(group) {
      var key = group.getAttribute('data-tree-group');
      if (Object.prototype.hasOwnProperty.call(groups, key)) {
        group.classList.toggle('collapsed', groups[key] === false);
      }
      if (group.getAttribute('data-tree-active') === '1') {
        group.classList.remove('collapsed');
        if (groups[key] !== true) {
          groups[key] = true;
          changed = true;
        }
      }
    });
    if (changed) writeTreeGroups(groups);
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

  function bindCollapse() {
    var button = document.getElementById('left-collapse');
    var rail = document.querySelector('.col-left-rail');
    var leftCol = document.querySelector('.col-left');
    if (!leftCol) return;
    if (button) button.addEventListener('click', function() {
      leftCol.classList.toggle('collapsed');
      storage.setItem('eps.wb.leftCollapsed', leftCol.classList.contains('collapsed') ? '1' : '0');
    });
    if (rail) rail.addEventListener('click', function() {
      leftCol.classList.remove('collapsed');
      storage.setItem('eps.wb.leftCollapsed', '0');
    });
  }

  function bindDock() {
    var dock = document.querySelector('.workbench-dock');
    var toggle = document.getElementById('dock-toggle');
    if (toggle && dock) {
      toggle.addEventListener('click', function() {
        dock.classList.toggle('collapsed');
        storage.setItem('eps.wb.dockCollapsed', dock.classList.contains('collapsed') ? '1' : '0');
      });
    }
    document.querySelectorAll('[data-dock-tab]').forEach(function(tab) {
      tab.addEventListener('click', function() {
        var key = tab.getAttribute('data-dock-tab');
        document.querySelectorAll('[data-dock-tab]').forEach(function(item) {
          item.classList.toggle('active', item === tab);
        });
        document.querySelectorAll('[data-dock-panel]').forEach(function(panel) {
          panel.classList.toggle('active', panel.getAttribute('data-dock-panel') === key);
        });
        storage.setItem('eps.wb.dockTab', key);
      });
    });
  }

  function bindRightTabs() {
    document.querySelectorAll('[data-rt-tab]').forEach(function(tab) {
      tab.addEventListener('click', function() {
        var key = tab.getAttribute('data-rt-tab');
        document.querySelectorAll('[data-rt-tab]').forEach(function(item) {
          item.classList.toggle('active', item === tab);
        });
        document.querySelectorAll('[data-rt-panel]').forEach(function(panel) {
          panel.classList.toggle('active', panel.getAttribute('data-rt-panel') === key);
        });
        storage.setItem('eps.wb.rightTab', key);
      });
    });
  }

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
      function cleanupResize(upEvent) {
        handle.classList.remove('active');
        if (upEvent && handle.hasPointerCapture(upEvent.pointerId)) {
          try {
          handle.releasePointerCapture(upEvent.pointerId);
          } catch (error) {}
        }
        window.removeEventListener('pointermove', move);
        window.removeEventListener('pointerup', cleanupResize);
        window.removeEventListener('pointercancel', cleanupResize);
        handle.removeEventListener('lostpointercapture', cleanupResize);
      }
      window.addEventListener('pointermove', move);
      window.addEventListener('pointerup', cleanupResize);
      window.addEventListener('pointercancel', cleanupResize);
      handle.addEventListener('lostpointercapture', cleanupResize);
    });
  }

  applyStoredLayout();
  bindCollapse();
  bindDock();
  bindDockResize();
  bindModuleTreeGroups();
  bindRightTabs();
  bindResizeHandles();
})();
"""
