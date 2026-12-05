import { el } from './dom.js';
import { renderWelcomeView } from './views/welcome.js';
import { renderStylesView } from './views/styles.js';
import { renderStyleDetailView } from './views/style-detail.js';
import { renderInteractionView } from './views/interaction.js';
import { renderToolsView } from './views/tools.js';
import { renderProjectView } from './views/project.js';

const TABS = [
  { id: 'welcome', label: '00 总览' },
  { id: 'styles', label: '01 风格库' },
  { id: 'interaction', label: '02 交互习惯' },
  { id: 'tools', label: '03 工具接入' },
  { id: 'project', label: '04 项目门禁' },
];

const SKINS = [
  { id: 'kinetic', label: '纸墨海报' },
  { id: 'editorial', label: '校样' },
  { id: 'workbench', label: '工作台' },
];

export const kineticBentoKit = {
  id: 'kinetic-bento',
  name: 'Kinetic Bento (03-beta-v2-creative)',
  description: '03-beta-v2-creative ink-and-paper tokens with functional Bento hub, 4-slide specimen deck, Editorial habits, and Workbench connectors.',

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
    function syncDomAttributes(state) {
      document.documentElement.dataset.theme = state.previewTheme === 'dark' ? 'dark' : 'light';
      document.documentElement.dataset.studioSkin = state.activeSkin || 'kinetic';
    }

    function render() {
      const state = getState();
      syncDomAttributes(state);

      const header = el(
        'header',
        { className: 'studio-header' },
        el(
          'div',
          { className: 'brand-group' },
          el(
            'div',
            { className: 'brand-title-row' },
            el('h1', { className: 'brand-title', id: 'studio-title' }, state.title || 'MAUS Studio'),
            el('span', { className: 'version-pill', id: 'studio-version' }, state.version || '0.8.0-beta'),
          ),
          el('p', { className: 'brand-subtitle' }, '集中管理你的风格档案、沟通与打回底线、外部工具与工程门禁'),
        ),
        el(
          'div',
          { className: 'header-actions' },
          el(
            'div',
            { className: 'skin-switch', role: 'group', 'aria-label': '配色皮肤微调' },
            ...SKINS.map((sk) =>
              el(
                'button',
                {
                  type: 'button',
                  className: `skin-btn ${state.activeSkin === sk.id ? 'active' : ''}`,
                  onClick: () => actions.setSkin(sk.id),
                },
                sk.label,
              ),
            ),
          ),
          el('span', { className: 'status-pill', id: 'save-status', role: 'status', 'aria-live': 'polite' }, state.statusText || '就绪'),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              id: 'theme-toggle-btn',
              'aria-label': '切换亮暗主题',
              onClick: () => actions.setPreviewTheme(state.previewTheme === 'dark' ? 'light' : 'dark'),
            },
            state.previewTheme === 'dark' ? '亮色' : '暗色',
          ),
        ),
      );

      const activeTabId = state.route === 'styleDetail' ? 'styles' : state.route;
      const nav = el(
        'nav',
        { className: 'tab-bar', role: 'tablist', 'aria-label': 'MAUS Studio 功能分区' },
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

      const alertBanner = state.errorMessage
        ? el(
            'div',
            { className: 'alert-banner', role: 'alert' },
            el('span', {}, state.errorMessage),
            el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.clearError() }, '关闭'),
          )
        : null;

      const toastBanner = state.toastText
        ? el(
            'div',
            { className: 'toast-banner', role: 'status' },
            el('span', {}, state.toastText),
            el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.showToast('') }, '知道了'),
          )
        : null;

      const main = el('main', { className: 'studio-main' }, kineticBentoKit.renderView(state.route, state, actions));

      rootEl.replaceChildren(...[header, nav, alertBanner, toastBanner, main].filter(Boolean));
    }

    if (!keyListenerBound) {
      keyListenerBound = true;
      window.addEventListener('keydown', (e) => {
        const cur = getState();
        if (cur.route !== 'styleDetail') return;
        const tag = (e.target && e.target.tagName) ? e.target.tagName.toUpperCase() : '';
        if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
        if (e.key === 'ArrowLeft') {
          e.preventDefault();
          actions.stepSlide(-1);
        } else if (e.key === 'ArrowRight') {
          e.preventDefault();
          actions.stepSlide(1);
        }
      });
    }

    const unsubscribe = actions.subscribe(render);
    render();
    return unsubscribe;
  },
};
