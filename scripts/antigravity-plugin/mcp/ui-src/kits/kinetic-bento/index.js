import { deliverAction, el, triggerBlobDownload } from './dom.js';
import { renderWelcomeView } from './views/welcome.js';
import { renderStylesView } from './views/styles.js';
import { renderStyleDetailView } from './views/style-detail.js';
import { renderHabitsModal, renderInteractionView } from './views/interaction.js';
import { renderToolsView } from './views/tools.js';
import { renderProjectView } from './views/project.js';

const SKINS = [
  { id: 'mineral', label: '矿石账本' },
  { id: 'atelier', label: '静谧工坊' },
  { id: 'kinetic', label: '纸墨海报' },
  { id: 'editorial', label: '刊物校样' },
  { id: 'workbench', label: '冷灰工作台' },
];

const TABS = [
  { id: 'welcome', label: '总览', mobileLabel: '总览', icon: 'M3 3h6v6H3zm8 0h6v6h-6zM3 11h6v6H3zm8 0h6v6h-6z' },
  { id: 'styles', label: '前端风格', mobileLabel: '前端风格', icon: 'M3 4h14v12H3zm2 3h10v2H5zm0 4h6v2H5z' },
  { id: 'interaction', label: '开发风格', mobileLabel: '开发风格', icon: 'M4 6h12M4 10h9M4 14h6' },
  { id: 'tools', label: '工具接入', mobileLabel: '工具', icon: 'M6 5l-3 5 3 5M14 5l3 5-3 5M11 4l-2 12' },
  { id: 'project', label: '当前项目', mobileLabel: '项目', icon: 'M3 5h5l2 2h7v8H3z' },
];

function navIconSvg(pathD, isGrid) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 20 20');
  svg.setAttribute('width', '18');
  svg.setAttribute('height', '18');
  svg.setAttribute('fill', isGrid ? 'currentColor' : 'none');
  if (!isGrid) {
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '1.6');
    svg.setAttribute('stroke-linecap', 'square');
  }
  svg.setAttribute('aria-hidden', 'true');
  const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  p.setAttribute('d', pathD);
  svg.appendChild(p);
  return svg;
}

function brandLogoSvg() {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'brand-mark');
  svg.setAttribute('viewBox', '0 0 20 20');
  svg.setAttribute('aria-hidden', 'true');
  const specs = [
    { x: '2', y: '2', w: '7', h: '7', fill: 'var(--ui-ink)', op: '1' },
    { x: '11', y: '2', w: '7', h: '7', fill: 'var(--ui-accent)', op: '1' },
    { x: '2', y: '11', w: '7', h: '7', fill: 'var(--ui-ink)', op: '0.28' },
    { x: '11', y: '11', w: '7', h: '7', fill: 'var(--ui-ink)', op: '0.68' },
  ];
  for (const r of specs) {
    const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    rect.setAttribute('x', r.x);
    rect.setAttribute('y', r.y);
    rect.setAttribute('width', r.w);
    rect.setAttribute('height', r.h);
    rect.setAttribute('fill', r.fill);
    if (r.op !== '1') rect.setAttribute('opacity', r.op);
    svg.appendChild(rect);
  }
  return svg;
}

function tabCountFor(tabId, data = {}) {
  if (tabId === 'styles') return String((data.packs || []).length);
  if (tabId === 'interaction') {
    const g = (data.habits?.habits || []).filter((h) => h.enabled).length;
    const p = (data.project_habits?.habits || []).filter((h) => h.enabled).length;
    return String(g + p);
  }
  if (tabId === 'tools') {
    const conn = (data.design_tools || []).filter((t) => (t.detected_via || []).length > 0).length;
    return String(conn + (data.custom_tools?.tools || []).length);
  }
  if (tabId === 'project') {
    const mods = new Set(data.project?.modules || []);
    const hasMod = (k) => [...mods].some((m) => m === k || m.startsWith(`${k}:`));
    const vis = ['ui', 'prompt'].filter(hasMod).length;
    const code = ['delivery', 'critique', 'review', 'structure', 'security'].filter(hasMod).length;
    return `${vis + code}/7`;
  }
  return '';
}

export const kineticBentoKit = {
  id: 'kinetic-bento',
  name: 'Kinetic Bento / Mineral Ledger',
  description: 'Mineral hairline ledger & curated gallery UI kit preserving 5 selectable Studio skins and full accessibility.',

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
      document.documentElement.dataset.studioSkin = state.activeSkin || 'mineral';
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
        // Ignore inputs without text selection range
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
          // Ignore unsupported selection types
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
        { className: 'modal-backdrop', onClick: () => actions.closeCopyFallbackModal() },
        card,
      );
    }

    function buildProfileModal(state, actions, requestClose, { isEntering = false } = {}) {
      let pBundleEl;
      const preview = state.uiDrafts?.profileImportPreview || null;
      const cfgDir = state.data?.config_dir || '~/.config/make-a-useful-slop';
      const card = el(
        'div',
        {
          className: 'modal-card profile-modal-card',
          role: 'dialog',
          'aria-modal': 'true',
          'aria-labelledby': 'profile-modal-title',
          onClick: (e) => e.stopPropagation(),
        },
        el(
          'div',
          { className: 'modal-head' },
          el(
            'div',
            { className: 'profile-modal-title-group' },
            el('h3', { id: 'profile-modal-title', className: 'modal-title' }, '全局便携档案与跨设备迁移'),
            el('span', { className: 'mono-sm' }, cfgDir),
          ),
          el(
            'button',
            {
              type: 'button',
              id: 'close-profile-modal',
              className: 'btn btn-outline btn-compact',
              onClick: () => requestClose(),
            },
            '关闭',
          ),
        ),
        el(
          'p',
          { className: 'modal-desc' },
          '打包全部沟通偏好、带标签工程习惯、个人风格画板、外接工具与设计库；与单个选项卡无关。',
        ),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-ink',
              onClick: () => actions.exportMausProfile(),
            },
            '生成完整档案',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              onClick: async () => {
                const raw = (pBundleEl?.value || state.uiDrafts?.profileBundleJson || '').trim();
                const textToSave = raw || (await actions.exportMausProfile())?.bundle_json || '';
                if (!textToSave) return;
                if (!triggerBlobDownload(textToSave, 'maus-profile-bundle.json')) {
                  deliverAction(textToSave, 'MAUS 完整个人档案', actions);
                }
              },
            },
            '下载 JSON 文件',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              onClick: () => actions.importMausProfile(pBundleEl.value, 'merge', true),
            },
            '预览导入差异',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-primary',
              onClick: () => actions.importMausProfile(pBundleEl.value, 'merge', false),
            },
            '合并导入',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-danger',
              onClick: () => actions.importMausProfile(pBundleEl.value, 'overwrite', false),
            },
            '覆盖导入',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              onClick: () => {
                const txt = pBundleEl.value.trim();
                if (!txt) {
                  actions.reportValidationError('请先点“生成完整档案”再复制。');
                  return;
                }
                deliverAction(txt, 'MAUS 完整个人档案备份', actions);
              },
            },
            '复制或发送备份',
          ),
        ),
        (pBundleEl = el('textarea', {
          className: 'textarea-code',
          'data-focus-key': 'portable-profile-json',
          rows: 7,
          placeholder: '点上方“生成完整档案”，或粘贴来自其他电脑/客户端的 maus-profile-bundle-1 JSON',
          value: state.uiDrafts?.profileBundleJson || '',
          onInput: (e) => actions.setUiDraft('profileBundleJson', e.target.value),
        })),
        preview
          ? el(
              'div',
              { className: 'sample-callout' },
              `预览结果：将新增 ${preview.habits_added || 0} 条习惯，更新 ${preview.habits_updated || 0} 条，新增 ${preview.packs_added || 0} 套画板，新增 ${preview.libraries_added || 0} 个设计库与 ${preview.tools_added || 0} 个工具。`,
            )
          : null,
      );
      return el(
        'div',
        {
          className: `modal-backdrop profile-modal-backdrop ${isEntering ? 'is-entering' : ''}`,
          onClick: (e) => {
            if (e.target === e.currentTarget) requestClose();
          },
        },
        card,
      );
    }

    let lastModalTriggerId = '';
    let lastModalTriggerKey = '';
    let prevProfileModalOpen = false;
    let prevHabitsModalOpen = false;
    let savedBodyOverflow = null;
    let prevMainRoute = '';
    let prevWelcomeProject = '';

    function requestCloseShellModal(backdropSel, cardSel, closeAction) {
      const backdrop = rootEl.querySelector(backdropSel);
      const card = backdrop?.querySelector(cardSel);
      const reduced = Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
      if (!backdrop || !card || backdrop.classList.contains('is-closing') || reduced) {
        closeAction();
        return;
      }
      const dur = parseFloat(getComputedStyle(card).transitionDuration || '0');
      if (!(dur > 0)) {
        closeAction();
        return;
      }
      backdrop.classList.add('is-closing');
      const onEnd = (ev) => {
        if (ev.target !== card) return;
        card.removeEventListener('transitionend', onEnd);
        if (backdrop.isConnected && backdrop.classList.contains('is-closing')) {
          closeAction();
        }
      };
      card.addEventListener('transitionend', onEnd);
    }

    function requestCloseProfileModal() {
      requestCloseShellModal('.profile-modal-backdrop', '.profile-modal-card', () => actions.setProfileModalOpen(false));
    }

    function requestCloseHabitsModal() {
      requestCloseShellModal('.habits-modal-backdrop', '.habits-modal-card', () => actions.setHabitsModalOpen(false));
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
      const activeTabId = state.route === 'styleDetail' ? 'styles' : state.route;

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

      const skinSelect = el(
        'select',
        {
          className: 'header-skin-select desktop-only',
          'data-focus-key': 'header-skin-switch',
          'aria-label': '选择工作台皮肤',
          value: state.activeSkin || 'mineral',
          onChange: (e) => actions.setSkin(e.target.value),
        },
        ...SKINS.map((sk) =>
          el('option', { value: sk.id, selected: (state.activeSkin || 'mineral') === sk.id }, sk.label),
        ),
      );

      const themeBtn = el(
        'button',
        {
          type: 'button',
          className: 'theme-btn',
          id: 'theme-toggle-btn',
          'aria-label': '切换面板亮暗色',
          onClick: () => actions.setPreviewTheme(state.previewTheme === 'dark' ? 'light' : 'dark', true),
        },
        state.previewTheme === 'dark' ? '☀ 浅色' : '◐ 深色',
      );

      const showStatusText = state.statusText && !String(state.title || '').includes(state.statusText)
        ? state.statusText
        : '就绪';

      const quickBindBtn = showQuickBind
        ? el(
            'button',
            {
              type: 'button',
              className: 'live-pill',
              title: `切换到实时对话项目：${liveSession.name || '当前项目'}`,
              onClick: () => actions.bindLiveSession(liveSession.workspace_path),
            },
            el('span', { className: 'live-dot' }),
            el('span', { className: 'live-pill-name' }, `实时对话：${liveSession.name || '当前项目'}`),
            el('strong', {}, '切换'),
          )
        : null;

      const desktopNav = el(
        'nav',
        { className: 'desktop-nav', role: 'tablist', 'aria-label': 'MAUS Studio 功能导航' },
        ...TABS.map((t) => {
          const cnt = tabCountFor(t.id, state.data);
          return el(
            'button',
            {
              type: 'button',
              role: 'tab',
              'aria-selected': activeTabId === t.id ? 'true' : 'false',
              className: `tab-btn ${activeTabId === t.id ? 'active' : ''}`,
              onClick: () => actions.navigate(t.id),
            },
            el('span', {}, t.label),
            cnt ? el('span', { className: 'nav-count metric-num' }, cnt) : null,
          );
        }),
      );

      const header = el(
        'header',
        { className: 'studio-header' },
        el(
          'div',
          { className: 'header-inner' },
          el(
            'button',
            { type: 'button', className: 'brand-title-row', onClick: () => actions.navigate('welcome') },
            brandLogoSvg(),
            el('h1', { className: 'brand-title', id: 'studio-title' }, state.title || 'MAUS Studio'),
            el('span', { className: 'version-pill', id: 'studio-version' }, state.version || '0.8.0-beta'),
          ),
          desktopNav,
          el(
            'div',
            { className: 'header-actions' },
            quickBindBtn,
            projSelect,
            skinSelect,
            el('span', { className: 'status-pill desktop-only', id: 'save-status', role: 'status', 'aria-live': 'polite' }, showStatusText),
          ),
          themeBtn,
        ),
      );

      const curWsPath = state.data?.project?.workspace_path || '';
      const isEnteringWelcome = state.route === 'welcome' && (prevMainRoute !== 'welcome' || prevWelcomeProject !== curWsPath);
      const viewState = state.route === 'welcome' ? { ...state, opsEntering: isEnteringWelcome } : state;
      const chrome = el('div', { className: 'studio-chrome' }, header);
      const main = el('main', { className: 'studio-main' }, kineticBentoKit.renderView(state.route, viewState, actions));
      prevMainRoute = state.route;
      prevWelcomeProject = curWsPath;

      const mobileBottomNav = el(
        'nav',
        { className: 'mobile-bottom-nav', role: 'tablist', 'aria-label': '底部主导航' },
        ...TABS.map((t) =>
          el(
            'button',
            {
              type: 'button',
              role: 'tab',
              'aria-selected': activeTabId === t.id ? 'true' : 'false',
              className: `mobile-tab ${activeTabId === t.id ? 'active' : ''}`,
              onClick: () => actions.navigate(t.id),
            },
            navIconSvg(t.icon, t.id === 'welcome'),
            el('span', {}, t.mobileLabel),
            el('span', { className: 'mobile-tab-bar' }),
          ),
        ),
      );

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

      const nextProfileOpen = Boolean(state.openDrawers?.profileModal);
      const nextHabitsOpen = Boolean(state.openDrawers?.habitsModal);
      const prevAnyModal = prevProfileModalOpen || prevHabitsModalOpen;
      const nextAnyModal = nextProfileOpen || nextHabitsOpen;

      if (nextAnyModal && !prevAnyModal) {
        const activeEl = document.activeElement;
        lastModalTriggerId = activeEl?.id || '';
        lastModalTriggerKey = activeEl?.dataset?.focusKey || '';
        if (savedBodyOverflow === null) {
          savedBodyOverflow = document.body.style.overflow || '';
        }
        document.body.style.overflow = 'hidden';
      } else if (!nextAnyModal && prevAnyModal) {
        if (savedBodyOverflow !== null) {
          document.body.style.overflow = savedBodyOverflow;
          savedBodyOverflow = null;
        }
      }

      const modalLayer = buildModal(state.copyFallbackModal)
        || (nextProfileOpen
          ? buildProfileModal(state, actions, requestCloseProfileModal, { isEntering: !prevProfileModalOpen })
          : null)
        || (nextHabitsOpen
          ? renderHabitsModal(state, actions, requestCloseHabitsModal, { isEntering: !prevHabitsModalOpen })
          : null);

      const prevStyles = rootEl.querySelector('[data-styles-view="1"]');
      const nextStyles = main.querySelector('[data-styles-view="1"]');
      const activeKey = document.activeElement?.dataset?.focusKey || '';

      if (state.route === 'styles' && prevStyles && nextStyles && activeKey === 'styles-search') {
        const oldPills = prevStyles.querySelector('[data-styles-pills="1"]');
        const newPills = nextStyles.querySelector('[data-styles-pills="1"]');
        if (oldPills && newPills) oldPills.replaceWith(newPills);
        const oldResults = prevStyles.querySelector('[data-styles-results="1"]');
        const newResults = nextStyles.querySelector('[data-styles-results="1"]');
        if (oldResults && newResults) oldResults.replaceWith(newResults);
        for (const oldOverlay of rootEl.querySelectorAll(':scope > .floating-stack, :scope > .modal-backdrop')) {
          oldOverlay.remove();
        }
        if (floatingStack) rootEl.appendChild(floatingStack);
        if (modalLayer) rootEl.appendChild(modalLayer);
      } else if (nextHabitsOpen && prevHabitsModalOpen && activeKey === 'habit-search') {
        const curCard = rootEl.querySelector(':scope > .habits-modal-backdrop > .habits-modal-card');
        const nextCard = modalLayer?.querySelector('.habits-modal-card');
        if (curCard && nextCard) {
          const oldTags = curCard.querySelector('[data-habit-tags="1"]');
          const newTags = nextCard.querySelector('[data-habit-tags="1"]');
          if (oldTags && newTags) oldTags.replaceWith(newTags);
          const oldResults = curCard.querySelector('[data-habit-results="1"]');
          const newResults = nextCard.querySelector('[data-habit-results="1"]');
          if (oldResults && newResults) oldResults.replaceWith(newResults);
          for (const oldNotice of rootEl.querySelectorAll(':scope > .floating-stack')) {
            oldNotice.remove();
          }
          if (floatingStack) rootEl.appendChild(floatingStack);
        } else {
          rootEl.replaceChildren(...[chrome, main, mobileBottomNav, floatingStack, modalLayer].filter(Boolean));
        }
      } else {
        rootEl.replaceChildren(...[chrome, main, mobileBottomNav, floatingStack, modalLayer].filter(Boolean));
      }

      if (nextProfileOpen && !prevProfileModalOpen) {
        const focusBtn = rootEl.querySelector('#close-profile-modal');
        if (focusBtn && typeof focusBtn.focus === 'function') {
          focusBtn.focus({ preventScroll: true });
        }
      } else if (nextHabitsOpen && !prevHabitsModalOpen) {
        const focusTarget = (state.openDrawers?.habitFormOpen
          && rootEl.querySelector('.habits-modal-card [data-focus-key="habit-rule"]'))
          || rootEl.querySelector('.habits-modal-card [data-focus-key="habit-search"]')
          || rootEl.querySelector('#close-habits-modal');
        if (focusTarget && typeof focusTarget.focus === 'function') {
          focusTarget.focus({ preventScroll: true });
        }
      } else if (!nextAnyModal && prevAnyModal) {
        const restoreEl = (lastModalTriggerId && document.getElementById(lastModalTriggerId))
          || (lastModalTriggerKey && rootEl.querySelector(`[data-focus-key="${CSS.escape(lastModalTriggerKey)}"]`));
        if (restoreEl && typeof restoreEl.focus === 'function') {
          restoreEl.focus({ preventScroll: true });
        }
        lastModalTriggerId = '';
        lastModalTriggerKey = '';
      } else if (state.pendingScrollTarget) {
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
      } else if (!nextAnyModal) {
        restoreFocusState(focusSnap);
      }
      syncScaledStages();
      requestAnimationFrame(syncScaledStages);

      prevProfileModalOpen = nextProfileOpen;
      prevHabitsModalOpen = nextHabitsOpen;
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
        if (e.key === 'Escape' && cur.openDrawers?.habitsModal) {
          e.preventDefault();
          requestCloseHabitsModal();
          return;
        }
        if (e.key === 'Escape' && cur.openDrawers?.profileModal) {
          e.preventDefault();
          requestCloseProfileModal();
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
    return () => {
      unsubscribe();
      if (savedBodyOverflow !== null) {
        document.body.style.overflow = savedBodyOverflow;
        savedBodyOverflow = null;
      }
    };
  },
};
