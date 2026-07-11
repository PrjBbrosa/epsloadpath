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


def get_workbench_layout_js() -> str:
    """返回工作台客户端布局脚本。"""
    return """
(function() {
  document.body.classList.remove('results-stale');
  var storage = window.localStorage;
  var root = document.querySelector('.stage1-shell');
  var cols = document.querySelector('.workbench-cols');
  var scrollArea = document.querySelector('.topology-scroll-area');
  var frame = document.querySelector('.topology-scale-frame');
  var zoomContent = document.querySelector('.topology-zoom-content');
  var canvas = document.querySelector('.topology-canvas');
  var programmaticCentering = false;

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function numberFromStorage(key, fallback) {
    var raw = storage.getItem(key);
    var parsed = raw === null ? NaN : Number(raw);
    return Number.isFinite(parsed) ? parsed : fallback;
  }

  function setUserScale(value) {
    var userScale = clamp(value, 0.4, 2);
    document.documentElement.style.setProperty('--topology-user-scale', String(userScale));
    document.querySelectorAll('.topology-container').forEach(function(container) {
      container.style.setProperty('--topology-user-scale', String(userScale));
    });
    storage.setItem('eps.wb.topologyUserScale', String(userScale));
    updateTopologyScaleFrame();
  }

  function currentUserScale() {
    return numberFromStorage('eps.wb.topologyUserScale', 1);
  }

  function currentFitScale() {
    var owner = document.querySelector('.topology-container') || document.documentElement;
    var raw = getComputedStyle(owner).getPropertyValue('--topology-fit-scale');
    var parsed = Number(raw);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : 1;
  }

  function updateTopologyScaleFrame() {
    if (!frame) return;
    var content = zoomContent || canvas;
    if (!content) return;
    var container = document.querySelector('.topology-container');
    var userScale = currentUserScale();
    var fitScale = currentFitScale();
    var scale = fitScale * userScale;
    if (container) container.style.setProperty('--topology-scale', String(scale));
    document.documentElement.style.setProperty('--topology-scale', String(scale));
    frame.style.width = Math.ceil(content.offsetWidth * scale) + 'px';
    frame.style.height = Math.ceil(content.offsetHeight * scale) + 'px';
    var label = document.getElementById('topo-zoom-level');
    if (label) label.textContent = Math.round(userScale * 100) + '%';
    window.requestAnimationFrame(function() {
      centerTopologyView(false);
    });
  }

  function centerTopologyView(force) {
    if (!scrollArea) return;
    if (!force && window.sessionStorage.getItem('eps.wb.topologyUserPanned') === '1') return;
    programmaticCentering = true;
    scrollArea.scrollLeft = Math.max(0, (scrollArea.scrollWidth - scrollArea.clientWidth) / 2);
    scrollArea.scrollTop = Math.max(0, (scrollArea.scrollHeight - scrollArea.clientHeight) / 2 - 24);
    window.setTimeout(function() { programmaticCentering = false; }, 0);
  }

  function shouldSkipPan(target) {
    return Boolean(target && target.closest('[data-block], button, input, select, textarea, a'));
  }

  function bindTopologyPan() {
    if (!scrollArea || scrollArea._topologyPanBound) return;
    scrollArea._topologyPanBound = true;
    scrollArea.addEventListener('pointerdown', function(event) {
      if (shouldSkipPan(event.target)) return;
      event.preventDefault();
      window.sessionStorage.setItem('eps.wb.topologyUserPanned', '1');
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
      function cleanupPan(cleanupEvent) {
        scrollArea.classList.remove('is-panning');
        if (cleanupEvent && scrollArea.hasPointerCapture(cleanupEvent.pointerId)) {
          try {
            scrollArea.releasePointerCapture(cleanupEvent.pointerId);
          } catch (error) {}
        }
        window.removeEventListener('pointermove', move);
        window.removeEventListener('pointerup', cleanupPan);
        window.removeEventListener('pointercancel', cleanupPan);
        scrollArea.removeEventListener('lostpointercapture', cleanupPan);
      }
      window.addEventListener('pointermove', move);
      window.addEventListener('pointerup', cleanupPan);
      window.addEventListener('pointercancel', cleanupPan);
      scrollArea.addEventListener('lostpointercapture', cleanupPan);
    });
  }

  function bindTopologyScrollIntent() {
    if (!scrollArea || scrollArea._topologyScrollIntentBound) return;
    scrollArea._topologyScrollIntentBound = true;
    scrollArea.addEventListener('scroll', function() {
      if (programmaticCentering) return;
      window.sessionStorage.setItem('eps.wb.topologyUserPanned', '1');
    });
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
    setUserScale(currentUserScale());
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

  function bindZoom() {
    var zoomIn = document.getElementById('topo-zoom-in');
    var zoomOut = document.getElementById('topo-zoom-out');
    var zoomReset = document.getElementById('topo-zoom-reset');
    var center = document.getElementById('topo-center');
    if (zoomIn) zoomIn.addEventListener('click', function() { setUserScale(currentUserScale() + 0.15); });
    if (zoomOut) zoomOut.addEventListener('click', function() { setUserScale(currentUserScale() - 0.15); });
    if (zoomReset) zoomReset.addEventListener('click', function() {
      setUserScale(1);
      window.sessionStorage.removeItem('eps.wb.topologyUserPanned');
      centerTopologyView(true);
    });
    if (center) center.addEventListener('click', function() {
      window.sessionStorage.removeItem('eps.wb.topologyUserPanned');
      centerTopologyView(true);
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
  bindZoom();
  bindCollapse();
  bindDock();
  bindDockResize();
  bindModuleTreeGroups();
  bindRightTabs();
  bindResizeHandles();
  bindTopologyPan();
  bindTopologyScrollIntent();
  updateTopologyScaleFrame();
  window.__epsUpdateTopologyScaleFrame = updateTopologyScaleFrame;
  if (!window.__epsWorkbenchResizeBound) {
    window.__epsWorkbenchResizeBound = true;
    window.addEventListener('resize', function() {
      if (window.__epsUpdateTopologyScaleFrame) window.__epsUpdateTopologyScaleFrame();
    });
  }
})();
"""
