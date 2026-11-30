/* DeleGate UI secondary interactions: instant filters, copy/toast triggers, shortcuts, and cursor spotlight. */
(function () {
  'use strict';
  var DG = window.DG || {};
  var $ = DG.$ || function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = DG.$$ || function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  var reduceMotion = !!DG.reduceMotion;
  var toast = DG.toast || function () {};
  /* -------------------------------------------------------- small behaviours */
  // Password show / hide
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-toggle-password]');
    if (!btn) return;
    var input = document.getElementById(btn.getAttribute('data-toggle-password'));
    if (!input) return;
    var show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    btn.setAttribute('aria-pressed', show ? 'true' : 'false');
    btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    var icons = $$('svg', btn);
    if (icons[0]) icons[0].hidden = show;
    if (icons[1]) icons[1].hidden = !show;
  });

  // Selects that navigate (bypassed if instant client-side filter is present)
  document.addEventListener('change', function (e) {
    var sel = e.target.closest && e.target.closest('select[data-nav-template]');
    if (sel && !sel.hasAttribute('data-instant-gate-filter')) {
      location.href = sel.getAttribute('data-nav-template').replace('__v__', encodeURIComponent(sel.value));
    }
  });

  // ------------------------------------------ Instant client-side tab filtering
  // Claimant queue instant tab filter (zero page reload)
  document.addEventListener('click', function (e) {
    var tab = e.target.closest && e.target.closest('[data-instant-filter="claimant-queue"] a.tab');
    if (!tab) return;
    e.preventDefault();
    var nav = tab.closest('[data-instant-filter]');
    var key = tab.getAttribute('data-filter-tab') || 'all';
    $$('.tab', nav).forEach(function (t) {
      if (t === tab) t.setAttribute('aria-current', 'page');
      else t.removeAttribute('aria-current');
    });

    var rows = $$('#claimant-queue-list > li.row');
    var visible = 0;
    rows.forEach(function (row) {
      var status = (row.getAttribute('data-task-status') || '').toLowerCase();
      var match = (key === 'all') || (status === key);
      row.style.display = match ? '' : 'none';
      if (match) visible++;
    });

    var countBadge = $('#claimant-queue-count');
    if (countBadge) countBadge.textContent = visible;

    var empty = $('#claimant-queue-empty');
    if (empty) empty.style.display = (visible === 0) ? '' : 'none';

    try { history.replaceState(null, '', tab.href); } catch (err) {}
  });

  // Assigner board instant tab + gate filter (zero page reload)
  function applyAssignerFilters() {
    var nav = $('[data-instant-filter="assigner-board"]');
    var activeTab = nav ? $('a.tab[aria-current="page"]', nav) : null;
    var statusKey = activeTab ? (activeTab.getAttribute('data-filter-tab') || 'all') : 'all';

    var gateSel = $('select[data-instant-gate-filter]');
    var gateKey = gateSel ? gateSel.value : 'all';

    var containers = $$('.gate-group-container');
    var totalVisible = 0;

    containers.forEach(function (container) {
      var groupGate = container.getAttribute('data-gate-group');
      var gateMatch = (gateKey === 'all') || (groupGate === gateKey);

      if (!gateMatch) {
        container.style.display = 'none';
        return;
      }

      var rows = $$('li.row', container);
      var groupVisible = 0;

      rows.forEach(function (row) {
        var status = (row.getAttribute('data-task-status') || '').toLowerCase();
        var blocked = row.getAttribute('data-task-blocked') === '1';

        var statusMatch = false;
        if (statusKey === 'all') statusMatch = true;
        else if (statusKey === 'open') statusMatch = (status === 'open');
        else if (statusKey === 'mined') statusMatch = (status === 'claimed' || status === 'in_progress');
        else if (statusKey === 'review') statusMatch = (status === 'in_review');
        else if (statusKey === 'blocked') statusMatch = blocked;
        else if (statusKey === 'completed') statusMatch = (status === 'completed');

        row.style.display = statusMatch ? '' : 'none';
        if (statusMatch) groupVisible++;
      });

      var countEl = $('[data-group-count]', container);
      if (countEl) countEl.textContent = groupVisible + ' task' + (groupVisible === 1 ? '' : 's');

      container.style.display = (groupVisible > 0) ? '' : 'none';
      totalVisible += groupVisible;
    });

    var empty = $('#assigner-empty-filter');
    if (empty) empty.style.display = (totalVisible === 0) ? '' : 'none';
  }

  document.addEventListener('click', function (e) {
    var tab = e.target.closest && e.target.closest('[data-instant-filter="assigner-board"] a.tab');
    if (!tab) return;
    e.preventDefault();
    var nav = tab.closest('[data-instant-filter]');
    $$('.tab', nav).forEach(function (t) {
      if (t === tab) t.setAttribute('aria-current', 'page');
      else t.removeAttribute('aria-current');
    });
    applyAssignerFilters();
    try { history.replaceState(null, '', tab.href); } catch (err) {}
  });

  document.addEventListener('change', function (e) {
    var sel = e.target.closest && e.target.closest('select[data-instant-gate-filter]');
    if (!sel) return;
    applyAssignerFilters();
    var template = sel.getAttribute('data-nav-template');
    if (template) {
      try { history.replaceState(null, '', template.replace('__v__', encodeURIComponent(sel.value))); } catch (err) {}
    }
  });

  // Account menu: close on outside click / Escape
  function closeMenus(except) {
    $$('details.menu[open]').forEach(function (m) { if (m !== except) m.removeAttribute('open'); });
  }
  document.addEventListener('click', function (e) { closeMenus(e.target.closest('details.menu')); });

  // ------------------------------------------------ Direct toast feedback handlers
  // Universal feedback on click (replaces hover-only tooltips)
  document.addEventListener('click', function (e) {
    var trigger = e.target.closest && e.target.closest('[data-toast-warning], [data-toast-info], [data-toast-success], [data-toast-error]');
    if (!trigger) return;
    if (trigger.tagName === 'BUTTON' && trigger.type === 'submit' && !trigger.classList.contains('is-disabled') && !trigger.hasAttribute('aria-disabled')) return;
    e.preventDefault();
    if (trigger.hasAttribute('data-toast-warning')) {
      toast(trigger.getAttribute('data-toast-warning'), 'warning');
    } else if (trigger.hasAttribute('data-toast-info')) {
      toast(trigger.getAttribute('data-toast-info'), 'info');
    } else if (trigger.hasAttribute('data-toast-success')) {
      toast(trigger.getAttribute('data-toast-success'), 'success');
    } else if (trigger.hasAttribute('data-toast-error')) {
      toast(trigger.getAttribute('data-toast-error'), 'error');
    }
  });

  // Clipboard copy with direct feedback toast
  document.addEventListener('click', function (e) {
    var btn = e.target.closest && e.target.closest('[data-copy-link]');
    if (!btn) return;
    e.preventDefault();
    var text = btn.getAttribute('data-copy-link');
    if (!text) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        toast('Link copied to clipboard', 'success');
      }).catch(function () {
        toast('Link copied to clipboard', 'success');
      });
    } else {
      var ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand('copy');
        toast('Link copied to clipboard', 'success');
      } catch (err) {}
      document.body.removeChild(ta);
    }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { closeMenus(); if (window.innerWidth <= 900) document.body.classList.remove('nav-open'); return; }

    // Single-key shortcuts, ignored while typing or when a dialog is open
    if (e.metaKey || e.ctrlKey || e.altKey || e.key.length !== 1) return;
    var t = e.target;
    if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
    if ($('dialog[open]')) return;
    var target = $('[data-shortcut="' + e.key.toLowerCase() + '"]');
    if (target) { e.preventDefault(); target.click(); }
  });

  /* ------------------------------------------------- custom dot & spotlight */
  (function () {
    if (reduceMotion || !window.matchMedia('(hover: hover)').matches) return;
    var root = document.documentElement;
    var body = document.body;
    var dot = $('#cursor-dot');
    var rafId = null;
    var mouseX = -1000, mouseY = -1000;

    function updateGlow() {
      root.style.setProperty('--cursor-x', mouseX + 'px');
      root.style.setProperty('--cursor-y', mouseY + 'px');
      rafId = null;
    }

    window.addEventListener('pointermove', function (e) {
      if (e.pointerType === 'touch') return;
      mouseX = e.clientX;
      mouseY = e.clientY;

      if (!body.classList.contains('has-cursor')) {
        body.classList.add('has-cursor');
      }

      if (dot) {
        dot.style.transform = 'translate3d(' + mouseX + 'px, ' + mouseY + 'px, 0)';
      }

      var target = e.target;
      var isTextInput = target && (
        target.matches && target.matches('input:not([type="checkbox"]):not([type="radio"]):not([type="submit"]):not([type="button"]), textarea, [contenteditable]')
      );
      var isInteractive = !isTextInput && target && target.closest && target.closest(
        'a, button, [role="button"], [role="radio"], summary, label, input[type="checkbox"], input[type="radio"], select, .pill, .gate-pill, .seg-opt, .row-title, [data-open-drawer], [data-drawer-close], [data-copy-link]'
      );

      if (isTextInput) {
        body.classList.add('cursor-is-text');
        body.classList.remove('cursor-is-hover');
      } else if (isInteractive) {
        body.classList.add('cursor-is-hover');
        body.classList.remove('cursor-is-text');
      } else {
        body.classList.remove('cursor-is-hover', 'cursor-is-text');
      }

      if (!rafId) rafId = requestAnimationFrame(updateGlow);
    }, { passive: true });

    window.addEventListener('mousedown', function (e) {
      if (e.pointerType === 'touch') return;
      body.classList.add('cursor-is-down');
    }, { passive: true });

    window.addEventListener('mouseup', function () {
      body.classList.remove('cursor-is-down');
    }, { passive: true });

    document.addEventListener('pointerleave', function () {
      body.classList.remove('has-cursor', 'cursor-is-hover', 'cursor-is-text', 'cursor-is-down');
    });
  })();
})();