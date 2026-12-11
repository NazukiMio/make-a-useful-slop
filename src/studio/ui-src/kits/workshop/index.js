import { REQUIRED_VIEWS } from '../../core/kit-contract.js';
import { ROUTE_TO_VIEW, startWorkshop } from './app.js';

// Workshop kit: one persistent shell (overview, canvas, styles, tools, settings) driven by the store.
export const workshopKit = {
  id: 'workshop',
  name: 'MAUS Studio 工作台',
  description: '总览、画板批注、风格画廊、工具台与设置',
  views: REQUIRED_VIEWS,
  renderView(viewId) {
    return ROUTE_TO_VIEW[viewId] || null;
  },
  mount(rootEl, getState, actions) {
    return startWorkshop(rootEl, getState, actions);
  },
};
