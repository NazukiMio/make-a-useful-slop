import { locale, setLang } from '../../core/i18n.js';
import { REQUIRED_VIEWS } from '../../core/kit-contract.js';
import { ROUTE_TO_VIEW, startWorkshop } from './app.js';

// Workshop kit: one persistent shell (overview, canvas, styles, tools, settings) driven by the store.
export const workshopKit = {
  id: 'workshop',
  name: 'MAUS Studio workshop',
  description: 'Overview, canvas notes, style gallery, toolbox and settings',
  views: REQUIRED_VIEWS,
  renderView(viewId) {
    return ROUTE_TO_VIEW[viewId] || null;
  },
  mount(rootEl, getState, actions) {
    const root = document.documentElement;
    const syncLang = () => {
      const changed = setLang(getState().data?.prefs?.lang || navigator.language);
      root.lang = locale();
      return changed;
    };
    syncLang();
    let stop = startWorkshop(rootEl, getState, actions);
    // Words are read while rendering, so a new language needs a fresh mount; the open view stays.
    const unsubscribe = actions.subscribe(() => {
      if (!syncLang()) return;
      stop();
      stop = startWorkshop(rootEl, getState, actions, root.dataset.view);
    });
    return () => { unsubscribe(); stop(); };
  },
};
