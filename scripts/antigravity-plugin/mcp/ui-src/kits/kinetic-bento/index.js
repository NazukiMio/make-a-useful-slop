import { el } from './dom.js';
import { renderWelcomeView } from './views/welcome.js';
import { renderStylesView } from './views/styles.js';
import { renderStyleDetailView } from './views/style-detail.js';
import { renderInteractionView } from './views/interaction.js';
import { renderToolsView } from './views/tools.js';
import { renderProjectView } from './views/project.js';

const TABS = [
  { id: 'welcome', label: '总览' },
  { id: 'styles', label: '前端风格' },
  { id: 'interaction', label: '开发风格' },
  { id: 'tools', label: '工具接入' },
  { id: 'project', label: '当前项目' },
];

export const kineticBentoKit = {
  id: 'kinetic-bento',
  name: 'Kinetic Bento (03-beta-v2-creative)',
  description: '03-beta-v2-creative ink-and-paper tokens with L0/L1/L2 progressive disclosure, sticky navigation, in-viewport feedback, and isolated specimen previews.',

  renderView(viewId, state, actions) {
    switch (viewId) {
      case 'welcome':
        return renderWelcomeView(state, actions);
      case 'styles':
        return renderStylesView(state, actions);
      case 'styleDetail':
        return renderStyleDetailView(state, actions);
      case 'interaction':
        return renderInteractionView(state, actions);
      case 'tools':
        return renderToolsView(state, actions);
      case 'project':
        return renderProjectView(state, actions);
      default:
        return renderWelcomeView(state, actions);
    }
  },

  mount(rootEl, getState, actions) {
    let keyListenerBound = false;
    let stageObserver = null;

    function syncScaledStages() {
      for (const stage of rootEl.querySelectorAll('.scaled-stage[data-base-w]')) {
        const baseW = Number(stage.dataset.baseW || '1024');
        const rect = stage.getBoundingClientRect();
        if (rect.width > 20 && baseW > 0) {
          stage.style.setProperty('--stage-scale', String(rect.width / baseW));
        }
      }
    }

    function syncDomAttributes(state) {
      document.documentElement.dataset.theme = state.previewTheme === 'dark' ? 'dark' : 'light';
      document.documentElement.dataset.studioSkin = state.activeSkin || 'kinetic';
    }

    function captureFocusState() {
      const active = document.activeElement;
      if (!active || !rootEl.contains(active)) return null;
      const focusKey = active.dataset?.focusKey || '';
      if (!focusKey) return null;
      let start = null;
      let end = null;
      try {
        if (typeof active.selectionStart === 'number') {
          start = active.selectionStart;
          end = active.selectionEnd;
        }
      } catch {
        // Inputs like search/select may reject selectionStart on some types
      }
      return { focusKey, start, end };
    }

    function restoreFocusState(snap) {
      if (!snap) return;
      const target = rootEl.querySelector(`[data-focus-key="${CSS.escape(snap.focusKey)}"]`);
      if (!target || typeof target.focus !== 'function') return;
      target.focus({ preventScroll: true });
      if (snap.start !== null && typeof target.setSelectionRange === 'function') {
        try {
          target.setSelectionRange(snap.start, snap.end);
        } catch {
          // Ignore unsupported input types
        }
      }
    }

    function buildModal(modal) {
      if (!modal) return null;
      let taEl;
      let localStatusEl;
      const card = el(
        'div',
        {
          className: 'modal-card',
          role: 'dialog',
          'aria-modal': 'true',
          'aria-label': modal.label || '手动复制内容',
          onClick: (e) => e.stopPropagation(),
        },
        el(
          'div',
          { className: 'card-head-row' },
          el('h2', { className: 'section-heading' }, modal.label || '手动复制内容'),
          el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.closeCopyFallbackModal() }, '关闭'),
        ),
        el('p', { className: 'help-note' }, modal.reason || '请全选复制以下内容：'),
        (taEl = el('textarea', {
          className: 'textarea-code',
          rows: 6,
          readOnly: true,
          value: modal.text || '',
          onFocus: (e) => e.target.select(),
        })),
        (localStatusEl = el('p', { className: 'modal-copy-status' }, '提示：已自动全选下方文本，可直接按 Cmd+C / Ctrl+C。')),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-accent',
              onClick: async () => {
                taEl.focus();
                taEl.select();
                let ok = false;
                if (typeof document.execCommand === 'function') {
                  try {
                    ok = document.execCommand('copy');
                  } catch {
                    ok = false;
                  }
                }
                if (!ok) {
                  try {
                    if (navigator?.clipboard?.writeText) {
                      await navigator.clipboard.writeText(taEl.value);
                      ok = true;
                    }
                  } catch {
                    ok = false;
                  }
                }
                localStatusEl.textContent = ok
                  ? '已写入系统剪贴板，可以直接回到对话框粘贴。'
                  : '当前窗口拦截了自动复制，请直接按键盘 Cmd+C / Ctrl+C 复制上方已选中的文本。';
              },
            },
            '尝试复制',
          ),
          el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.closeCopyFallbackModal() }, '完成'),
        ),
      );
      queueMicrotask(() => {
        taEl.focus({ preventScroll: true });
        taEl.select();
      });
      return el(
        'div',
        {
          className: 'modal-backdrop',
          onClick: () => actions.closeCopyFallbackModal(),
        },
        card,
      );
    }

    function render() {
      const focusSnap = captureFocusState();
      const state = getState();
      syncDomAttributes(state);

      const savedProjects = state.data.saved_projects || [];
      const liveSession = state.data.live_session || {};
      const curWs = state.data.project?.workspace_path || state.data.active_workspace || '';
      const hasCurInSaved = savedProjects.some((p) => p.workspace_path === curWs);
      const showQuickBind = Boolean(
        liveSession?.workspace_path && (!liveSession.is_registered || liveSession.workspace_path !== curWs),
      );
      const projSelect = savedProjects.length
        ? el(
            'select',
            {
              className: 'header-proj-select',
              'data-focus-key': 'header-proj-switch',
              'aria-label': '切换已登记项目',
              value: hasCurInSaved ? curWs : '',
              onChange: (e) => {
                const v = e.target.value;
                if (v === '__NEW__') {
                  actions.navigate('project');
                } else if (v) {
                  actions.selectProject(v);
                }
              },
            },
            !hasCurInSaved
              ? el('option', { value: '', disabled: true, selected: true }, curWs ? '未登记目录' : '选择已登记项目…')
              : null,
            ...savedProjects.map((p) =>
              el(
                'option',
                { value: p.workspace_path, selected: hasCurInSaved && curWs === p.workspace_path },
                `${p.pinned ? '★ ' : ''}${p.name || p.workspace_path}`,
              ),
            ),
            el('option', { value: '__NEW__' }, '+ 管理项目列表…'),
          )
        : el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline btn-compact',
              onClick: () => actions.navigate('project'),
            },
            '+ 登记项目',
          );

      const quickBindBtn = showQuickBind
        ? el(
            'button',
            {
              type: 'button',
              className: 'btn btn-accent btn-compact live-bind-btn',
              onClick: () => actions.bindLiveSession(liveSession.workspace_path),
            },
            `接入对话：${liveSession.name || '当前项目'}`,
          )
        : null;

      const header = el(
        'header',
        { className: 'studio-header' },
        el(
          'div',
          { className: 'brand-title-row' },
          el('h1', { className: 'brand-title', id: 'studio-title' }, state.title || 'MAUS Studio'),
          el('span', { className: 'version-pill', id: 'studio-version' }, state.version || '0.8.0-beta'),
        ),
        el(
          'div',
          { className: 'header-actions' },
          quickBindBtn,
          projSelect,
          el('span', { className: 'status-pill', id: 'save-status', role: 'status', 'aria-live': 'polite' }, state.statusText || '就绪'),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline btn-compact',
              id: 'theme-toggle-btn',
              'aria-label': '切换面板亮暗色',
              onClick: () => actions.setPreviewTheme(state.previewTheme === 'dark' ? 'light' : 'dark', true),
            },
            state.previewTheme === 'dark' ? '亮色面板' : '暗色面板',
          ),
        ),
      );

      const activeTabId = state.route === 'styleDetail' ? 'styles' : state.route;
      const nav = el(
        'nav',
        { className: 'tab-bar', role: 'tablist', 'aria-label': 'MAUS Studio 功能导航' },
        ...TABS.map((t) =>
          el(
            'button',
            {
              type: 'button',
              role: 'tab',
              'aria-selected': activeTabId === t.id ? 'true' : 'false',
              className: `tab-btn ${activeTabId === t.id ? 'active' : ''}`,
              onClick: () => actions.navigate(t.id),
            },
            t.label,
          ),
        ),
      );

      const chrome = el('div', { className: 'studio-chrome' }, header, nav);
      const main = el('main', { className: 'studio-main' }, kineticBentoKit.renderView(state.route, state, actions));

      const alertBanner = state.errorMessage
        ? el(
            'div',
            { className: 'alert-banner floating-notice', role: 'alert' },
            el('span', { className: 'notice-text' }, state.errorMessage),
            el('button', { type: 'button', className: 'btn btn-outline btn-compact notice-close', onClick: () => actions.clearError() }, '关闭'),
          )
        : null;

      const toastBanner = state.toastText
        ? el(
            'div',
            { className: 'toast-banner floating-notice', role: 'status' },
            el('span', { className: 'notice-text' }, state.toastText),
            el('button', { type: 'button', className: 'btn btn-outline btn-compact notice-close', onClick: () => actions.showToast('') }, '知道了'),
          )
        : null;

      const floatingStack = (alertBanner || toastBanner)
        ? el('div', { className: `floating-stack ${state.route === 'styles' ? 'floating-stack-picker' : ''}` }, alertBanner, toastBanner)
        : null;

      const modalLayer = buildModal(state.copyFallbackModal);

      rootEl.classList.toggle('studio-picker-mode', state.route === 'styles');
      const prevPicker = rootEl.querySelector(':scope > .studio-main > .picker-view');
      const nextPicker = main.firstElementChild?.classList?.contains('picker-view') ? main.firstElementChild : null;
      const activeKey = document.activeElement?.dataset?.focusKey || '';

      if (state.route === 'styles' && prevPicker && nextPicker && activeKey === 'styles-search') {
        const prevScrollTop = prevPicker.querySelector('.picker-scroll-zone')?.scrollTop || 0;
        const oldChips = prevPicker.querySelector('.picker-top-zone .chip-group');
        const newChips = nextPicker.querySelector('.picker-top-zone .chip-group');
        if (oldChips && newChips) oldChips.replaceWith(newChips);
        const oldScroll = prevPicker.querySelector('.picker-scroll-zone');
        const newScroll = nextPicker.querySelector('.picker-scroll-zone');
        if (oldScroll && newScroll) {
          oldScroll.replaceWith(newScroll);
          newScroll.scrollTop = prevScrollTop;
        }
        const oldFooter = prevPicker.querySelector('.picker-footer');
        const newFooter = nextPicker.querySelector('.picker-footer');
        if (oldFooter && newFooter) oldFooter.replaceWith(newFooter);
        for (const oldOverlay of rootEl.querySelectorAll(':scope > .floating-stack, :scope > .modal-backdrop')) {
          oldOverlay.remove();
        }
        if (floatingStack) rootEl.appendChild(floatingStack);
        if (modalLayer) rootEl.appendChild(modalLayer);
      } else {
        const prevScrollTop = (state.route === 'styles' && prevPicker)
          ? (prevPicker.querySelector('.picker-scroll-zone')?.scrollTop || 0)
          : 0;
        rootEl.replaceChildren(...[chrome, main, floatingStack, modalLayer].filter(Boolean));
        if (prevScrollTop > 0 && state.route === 'styles' && !state.pendingScrollTarget) {
          const restoredScroll = rootEl.querySelector('.picker-scroll-zone');
          if (restoredScroll) restoredScroll.scrollTop = prevScrollTop;
        }
      }

      if (state.pendingScrollTarget) {
        const targetKey = state.pendingScrollTarget;
        actions.clearPendingScroll();
        if (targetKey === '__TOP__') {
          window.scrollTo({ top: 0, behavior: 'auto' });
        } else {
          requestAnimationFrame(() => {
            const target = rootEl.querySelector(`[data-scroll-target="${CSS.escape(targetKey)}"]`);
            if (target) {
              target.scrollIntoView({ behavior: 'auto', block: 'center' });
              const firstField = target.querySelector('input, select, textarea');
              if (firstField && typeof firstField.focus === 'function') {
                firstField.focus({ preventScroll: true });
              }
            }
          });
        }
      } else {
        restoreFocusState(focusSnap);
      }
      syncScaledStages();
      requestAnimationFrame(syncScaledStages);
    }

    if (!stageObserver && typeof ResizeObserver === 'function') {
      stageObserver = new ResizeObserver(() => syncScaledStages());
      stageObserver.observe(rootEl);
    }

    if (!keyListenerBound) {
      keyListenerBound = true;
      window.addEventListener('keydown', (e) => {
        const cur = getState();
        if (e.key === 'Escape' && cur.copyFallbackModal) {
          e.preventDefault();
          actions.closeCopyFallbackModal();
          return;
        }
        if (cur.route !== 'styleDetail') return;
        const tag = (e.target && e.target.tagName) ? e.target.tagName.toUpperCase() : '';
        if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
        const slideNode = rootEl.querySelector('[data-slide-count]');
        const slideCount = Number(slideNode?.dataset?.slideCount || 4);
        if (e.key === 'ArrowLeft') {
          e.preventDefault();
          actions.stepSlide(-1, slideCount);
        } else if (e.key === 'ArrowRight') {
          e.preventDefault();
          actions.stepSlide(1, slideCount);
        }
      });
    }

    const unsubscribe = actions.subscribe(render);
    render();
    return unsubscribe;
  },
};
