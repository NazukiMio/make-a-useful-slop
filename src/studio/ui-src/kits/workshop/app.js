import {
  applyDraftModuleChange,
  applyDraftTier,
  buildSealedChangePrompt,
  createBaseDraft,
  isDraftDirty,
} from '../../core/sealed-draft.js';
import { createCity, citySummary } from './city-page.js';
import { SHELL } from './shell.js';
import { esc, fitStages, packKeyOf, packSwatches, safeSwatch, thumbNode } from './thumb.js';

/*
 * Workshop kit controller. The page shell is static HTML (shell.js); every list and number in it is
 * filled from the store snapshot. Nothing here invents data: a section without real data is hidden.
 */

const EASE_OUT = 'cubic-bezier(0.22, 1, 0.36, 1)';
const EASE_IN = 'cubic-bezier(0.4, 0, 1, 1)';
const EASE_BOUNCE = 'cubic-bezier(0.34, 1.32, 0.64, 1)';
const EASE_IN_QUINT = 'cubic-bezier(0.64, 0, 0.78, 0)';
const EASE_OUT_EXPO = 'cubic-bezier(0.16, 1, 0.3, 1)';
const ICON = {
  check: '<svg class="ic ic-xs" viewBox="0 0 24 24" aria-hidden="true" style="stroke-width:2.6"><path d="m5 12 5 5 9-10"/></svg>',
  x: '<svg class="ic ic-xs" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  spark: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v4M12 17v4M3 12h4M17 12h4M6.3 6.3l2.5 2.5M15.2 15.2l2.5 2.5M6.3 17.7l2.5-2.5M15.2 8.8l2.5-2.5"/></svg>',
  send: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12 20 4l-6 16-3-7z"/><path d="m11 13 9-9"/></svg>',
  plus: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
};
const NAV = [
  ['home', '总览', '<path d="M5 20V11M12 20V5M19 20v-6"/>'],
  ['canvas', '画板', '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M9 21h6M12 17v4"/>'],
  ['styles', '风格', '<rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/>'],
  ['tools', '工具', '<path d="M14.5 6.5a3.5 3.5 0 0 0 4.6 4.6l-7.6 7.6a2.2 2.2 0 0 1-3.1-3.1l7.6-7.6z"/><path d="M5 5l3 3"/>'],
  ['settings', '设置', '<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="2.2"/><circle cx="15" cy="17" r="2.2"/>'],
];
const TITLES = { home: '总览', canvas: '画板与批注', styles: '风格画廊', tools: '工具台', settings: '设置' };
export const ROUTE_TO_VIEW = { welcome: 'home', styles: 'styles', styleDetail: 'styles', interaction: 'canvas', tools: 'tools', project: 'settings' };
const TRACK = {
  fe: { name: '前端体验', src: '真实浏览器截图盲审' },
  eng: { name: '工程审计', src: '代码与设计独立评审' },
  arch: { name: '结构公理', src: '模块依赖与单向边界检查' },
};
const HARNESS_LABEL = { auto: '自动', claude: 'Claude Code', codex: 'Codex', antigravity: 'Antigravity' };
const MODULES = [
  { id: 'gate', name: '通用提交检查', note: '检查代码规范、语法和测试', group: 'core' },
  { id: 'delivery', name: '真实运行验证', note: '交付前真跑测试', group: 'core' },
  { id: 'critique', name: '方案与范围把关', note: '动手前核对范围', group: 'core', levels: ['brief', 'full'], levelNames: ['简版', '完整'] },
  { id: 'review', name: '独立评审把关', note: '换个视角挑返工点', group: 'core' },
  { id: 'structure', name: '模块边界检查', note: '防止模块缠死', group: 'core' },
  { id: 'security', name: '敏感密钥拦截', note: '提交前拦截密钥', group: 'core', levels: ['light', 'full'], levelNames: ['基础', '完整'] },
  { id: 'ui', name: '前端设计与视觉检查', note: '对比度、溢出、压字', group: 'addon' },
  { id: 'prompt', name: '文档与提示词体积', note: '规则文件别太长', group: 'addon' },
];
const TIER_NAME = { light: '轻量', medium: '标准', heavy: '严格', custom: '自定义' };
const LEARN = { off: '关闭', ask: '主动提示', silent_wait: '自动学习', silent_promote: '自动学习+', unset: '未设置' };
const KIND = { fe: '前端', eng: '后端' };
const TOOL_CATS = { all: '全部', design: '设计', assets: '组件与素材', motion: '动效与视频', memory: '记忆', other: '其他' };
const ROLE_CAT = {
  design_reader: 'design', canvas_open: 'design', canvas_ai: 'design', canvas_ide: 'design', design_skill: 'design',
  assets_open: 'assets', brand_assets: 'assets', components_open: 'assets', components_blocks: 'assets', visual_assets: 'assets',
  motion_skill: 'motion', video_motion: 'motion',
};
const PRICING = {
  'open-source-free': '开源免费', 'open-source-free-optional-pro': '开源免费 · 可选 Pro', 'host-built-in': '宿主自带',
  'free-capped': '免费有限额', 'free-tier-and-open-ecosystem': '有免费档', 'freemium-or-paid': '免费版 / 付费',
  'freemium-or-subscription': '免费版 / 订阅', 'freemium-quota': '免费有限额', 'freemium-quota-or-paid-seat': '免费额度 / 付费席位',
};
const TOOL_COLORS = ['#4f54e0', '#0f766e', '#b45309', '#7c3aed', '#2563eb', '#be185d', '#475569', '#15803d', '#c2410c', '#0e7490'];
const PAGE_KINDS = { dash: '数据看板', canvas: '画布与编辑器', gallery: '相册与展示', list: '列表与表格', settings: '设置与偏好', landing: '落地页', pricing: '定价与方案', form: '表单与流程', article: '阅读与文章', generic: '通用页面' };
const KIND_WORDS = [
  ['landing', /首页|落地|主页|landing|home/i], ['pricing', /定价|价格|套餐|pricing/i], ['settings', /设置|偏好|配置|setting/i],
  ['dash', /看板|总览|仪表|数据|统计|dashboard/i], ['canvas', /画板|画布|编辑器|editor|canvas/i], ['gallery', /画廊|相册|展示|作品|gallery/i],
  ['list', /列表|归档|表格|清单|list|table/i], ['form', /表单|注册|登录|收银|结账|支付|form|checkout|login/i], ['article', /文章|阅读|博客|文档|article|blog|doc/i],
];
const LAYERS = [['color', '配色'], ['type', '字体'], ['layout', '版式骨架'], ['motion', '动效']];
const AXES = [
  ['contrast', '对比强度', 'Contrast', '柔和', '强烈', '<i class="a" style="left:14%;top:24%;width:32%;height:52%"></i><i class="b" style="left:54%;top:24%;width:32%;height:52%"></i>', 'ax-c'],
  ['finish', '精修程度', 'Finish', '手作', '精修', '<i style="left:16%;top:20%;width:68%;height:60%"></i>', 'ax-f'],
  ['density', '信息密度', 'Density', '宽松', '紧凑', null, 'ax-d'],
  ['weight', '视觉重量', 'Visual weight', '轻盈', '厚重', '<i style="left:16%;top:30%;width:68%"></i><i style="left:16%;top:62%;width:44%"></i>', 'ax-w'],
  ['tone', '情绪基调', 'Tone', '活泼', '沉稳', '<i class="a" style="left:16%;top:22%;width:30%;height:48%"></i><i class="b" style="left:52%;top:36%;width:30%;height:48%"></i>', 'ax-t'],
];
const AV_BASE = ['正文对比度至少 4.5:1', '文字不溢出、不压字、不被截断', '不拿假数据、假按钮冒充真功能', '主视觉用真实素材，不拿 CSS 色块凑数', '不在卡片里再套卡片', '交互元素有悬停、按下、加载和出错状态', '窄屏不出现横向滚动', '系统要求减弱动态效果时，只留淡入淡出', '文案不写解释性的空话'];
const CK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" aria-hidden="true"><path d="m5 12 5 5 9-10"/></svg>';
const MOTION_KEY = 'maus-studio-motion';

function parseViewport(vp) {
  const m = /^(\d{3,4})x(\d{3,4})$/.exec(String(vp || ''));
  return m ? { w: Number(m[1]), h: Number(m[2]) } : { w: 1440, h: 900 };
}
function vpLabel(vp) {
  const { w } = parseViewport(vp);
  return w <= 600 ? `手机 ${w}` : `桌面 ${w}`;
}
function fmtDay(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return `${String(d.getMonth() + 1).padStart(2, '0')}/${String(d.getDate()).padStart(2, '0')}`;
}
function ago(iso) {
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return '';
  const min = Math.round((Date.now() - t) / 60000);
  if (min < 1) return '刚刚';
  if (min < 60) return `${min} 分钟前`;
  if (min < 60 * 24) return `${Math.round(min / 60)} 小时前`;
  if (min < 60 * 24 * 7) return `${Math.round(min / 1440)} 天前`;
  return fmtDay(iso);
}
function hashColor(s) {
  let h = 0;
  for (const ch of String(s)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return TOOL_COLORS[h % TOOL_COLORS.length];
}
function initials(name) {
  const t = String(name || '').trim();
  if (!t) return '·';
  const words = t.split(/[\s_\-./]+/).filter(Boolean);
  if (words.length > 1 && /^[A-Za-z]/.test(words[0])) return (words[0][0] + words[1][0]).toUpperCase();
  return /^[A-Za-z]/.test(t) ? t.slice(0, 2).toUpperCase() : t.slice(0, 1);
}
function guessKind(name) {
  const hit = KIND_WORDS.find(([, re]) => re.test(name));
  return hit ? hit[0] : 'generic';
}
const baseName = (p) => String(p || '').split(/[\\/]/).filter(Boolean).pop() || String(p || '');

export function startWorkshop(rootEl, getState, actions) {
  rootEl.innerHTML = SHELL;
  const root = document.documentElement;
  const $ = (s, r = rootEl) => r.querySelector(s);
  const $$ = (s, r = rootEl) => [...r.querySelectorAll(s)];
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
  const mqNarrow = matchMedia('(max-width: 760px)');
  const mqMid = matchMedia('(max-width: 1180px)');
  const cleanups = [];
  const on = (target, ev, fn, opts) => { target.addEventListener(ev, fn, opts); cleanups.push(() => target.removeEventListener(ev, fn, opts)); };
  const store = { get: () => { try { return localStorage; } catch { return null; } } };
  const lsGet = (k) => { try { return JSON.parse(store.get()?.getItem(k) || 'null'); } catch { return null; } };
  const lsSet = (k, v) => { try { store.get()?.setItem(k, JSON.stringify(v)); } catch { /* storage blocked in sandbox */ } };

  let S = getState();
  const ui = {
    view: 'home', draftIdx: 0, boardIdx: 0, boardZoom: 1, boardCompare: false, track: 'fe', cat: 'all', picks: [], skipTodos: new Set(),
    scopePick: {}, habTab: 'active', habKind: 'all', habScope: 'all',
  };
  const D = () => S.data || {};
  const project = () => D().project || {};
  const ws = () => project().workspace_path || '';
  const canvasReady = () => S.canvas && S.canvas.ws === ws() && S.canvas.loaded;
  const allDrafts = () => (canvasReady() ? S.canvas.drafts : []);
  const drafts = () => allDrafts().filter((d) => (d.status || 'review') === 'review');
  const readyDrafts = () => allDrafts().filter((d) => d.status === 'ready');
  const archivedDrafts = () => allDrafts().filter((d) => d.status === 'archived');
  const annsOf = (id) => (canvasReady() ? S.canvas.annotations[id] || [] : []);
  const projName = () => {
    const p = (D().saved_projects || []).find((x) => x.workspace_path === ws());
    return (p && p.name) || baseName(ws()) || '未选项目';
  };
  const packs = () => D().packs || [];
  const packBy = (key) => packs().find((p) => packKeyOf(p) === key) || null;
  const packName = (key) => (packBy(key) || { name: key }).name || key;
  const prefix = () => D().shortcut_prefix || 'maus';
  const shortcut = (suffix, namespace = prefix()) => (
    D().host?.name === 'codex' ? `$maus${suffix}` : `/${namespace}${suffix}`
  );

  /* ---------------- Motion preference ---------------- */
  let motionPref = lsGet(MOTION_KEY) === 'off' ? 'off' : 'full';
  const still = () => root.dataset.motion === 'off';
  function syncMotion() {
    root.dataset.motion = (motionPref === 'off' || mqReduce.matches) ? 'off' : 'full';
    const off = still();
    $$('[data-motion-toggle]').forEach((b) => { b.setAttribute('aria-pressed', String(off)); b.title = off ? '恢复高级动效' : '关闭高级动效'; b.setAttribute('aria-label', b.title); });
    $('#set-motion').setAttribute('aria-checked', String(!off));
  }
  function setMotion(pref) { motionPref = pref; lsSet(MOTION_KEY, pref); syncMotion(); toast(pref === 'off' ? '已自动保存：已关闭高级动效' : '已自动保存：已开启高级动效'); }
  on(mqReduce, 'change', syncMotion);
  on(rootEl, 'click', (e) => { if (e.target.closest('[data-motion-toggle]')) setMotion(still() ? 'full' : 'off'); });
  on($('#set-motion'), 'click', () => setMotion(still() ? 'full' : 'off'));
  // An animation cancelled mid-way (a new view, a fast second click) rejects .finished with AbortError: expected.
  // Anything else is a real error and is thrown on.
  function ignoreAbort(err) {
    if (err?.name !== 'AbortError') throw err;
  }

  function anim(el, kf, opts, fadeKf) {
    if (still()) return el.animate(fadeKf || [{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'linear', fill: opts.fill });
    return el.animate(kf, opts);
  }

  /* ---------------- Theme ---------------- */
  const themeBtn = $('#theme-switch');
  function syncTheme() {
    const t = S.previewTheme === 'dark' ? 'dark' : 'light';
    root.dataset.theme = t;
    themeBtn.setAttribute('aria-checked', String(t === 'dark'));
  }
  on(themeBtn, 'click', () => actions.setPreviewTheme(root.dataset.theme === 'dark' ? 'light' : 'dark', true));

  /* ---------------- Toast + chat channel ---------------- */
  let toastTimer = 0; let toastUndo = null;
  function toast(msg, undo, isErr) {
    const t = $('#toast'); $('#toast-text').textContent = msg;
    toastUndo = undo || null; $('#toast-undo').hidden = !undo;
    t.classList.toggle('is-err', !!isErr);
    t.classList.add('is-on');
    clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('is-on'), undo ? 5200 : 3600);
  }
  on($('#toast-undo'), 'click', () => { const u = toastUndo; toastUndo = null; $('#toast').classList.remove('is-on'); if (u) u(); });
  // The store picks the channel: host message, clipboard, or a manual-copy dialog. It shows its own toast.
  async function sendToChat(text, what) {
    const res = await actions.deliverPrompt(text, what);
    return !!(res && res.ok);
  }

  /* ---------------- Navigation ---------------- */
  function navHTML(withLabel) {
    return NAV.map(([id, label, path]) => `<button class="nav-btn" type="button" data-nav="${id}" aria-label="${label}" title="${label}">
      <svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${path}</svg>${withLabel ? `<span class="nav-label">${label}</span>` : ''}${id === 'canvas' ? '<span class="nav-dot" data-draft-dot hidden></span>' : ''}</button>`).join('');
  }
  $('#rail').innerHTML = navHTML(false);
  $('#bottombar').innerHTML = navHTML(true);
  const UNIT_SEL = '.view-head, #ov > .plane, .sc, .dock-plane, .cat-head, .cat-grid > .tile, .board > *, .settings > .set';
  function viewUnits(v, horiz, sign) {
    const vh = innerHeight, vw = innerWidth;
    const list = [...v.querySelectorAll(UNIT_SEL)].map((el) => [el, el.getBoundingClientRect()])
      .filter(([, r]) => r.width > 0 && r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw);
    const key = (r) => (horiz ? r.left * 10 + r.top / 100 : Math.round(r.top / 40) * 10000 + r.left);
    list.sort((a, b) => sign * (key(a[1]) - key(b[1])));
    return list.slice(0, 14).map(([el]) => el);
  }
  let navSeq = 0; let navRun = []; let leaving = null;
  const trayWrap = $('#tray-wrap');
  function bounceTray() {
    if (!ui.picks.length) return;
    trayWrap.classList.add('is-on');
    if (!still()) trayWrap.animate([{ transform: 'translate(-50%, 130%)' }, { transform: 'translate(-50%, -6px)', offset: 0.7 }, { transform: 'translate(-50%, 0)' }], { duration: 480, easing: EASE_OUT });
  }
  function afterSwap(view, prev) {
    $$('.view').forEach((v) => v.classList.toggle('is-active', v.id === `view-${view}`));
    window.scrollTo({ top: 0 });
    if (view === 'styles') trayWrap.hidden = false; else if (!trayWrap.getAnimations().length) trayWrap.hidden = true;
    if (view === 'styles' && prev !== 'styles') bounceTray();
    requestAnimationFrame(syncJump);
    if (view === 'home') layout(false);
    if (view === 'tools') layoutDock();
    if (view === 'settings') syncSlides(false);
  }
  function dropLeaving() {
    if (!leaving) return;
    leaving.anims.forEach((a) => a.cancel());
    leaving.el.classList.remove('is-leaving'); leaving.el.style.marginTop = '';
    leaving = null;
  }
  function go(view, instant) {
    if (!TITLES[view]) view = 'home';
    const prev = ui.view;
    if (prev === 'canvas' && view !== 'canvas') closePop(false);
    const order = NAV.map((n) => n[0]);
    const sign = Math.sign(order.indexOf(view) - order.indexOf(prev)) || 1;
    ui.view = view; root.dataset.view = view;
    $$('.nav-btn[data-nav]').forEach((b) => (b.dataset.nav === view ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current')));
    if (view === 'canvas') renderBoard();
    const seq = ++navSeq;
    navRun.forEach((a) => a.cancel()); navRun = []; dropLeaving();
    const from = $('.view.is-active'); const to = $(`#view-${view}`);
    const title = $('#view-title');
    if (instant || !from || from === to) { title.textContent = TITLES[view]; afterSwap(view, prev); return; }
    if (still()) {
      title.textContent = TITLES[view]; afterSwap(view, prev);
      anim(to, [{ opacity: 0 }, { opacity: 1 }], { duration: 160 });
      return;
    }
    const horiz = mqNarrow.matches;
    const tr = (d) => (horiz ? `translateX(${d}px)` : `translateY(${d}px)`);
    if (prev === 'styles' && trayWrap.classList.contains('is-on')) {
      const ta = trayWrap.animate([{ transform: 'translate(-50%, 0)', opacity: 1 }, { transform: 'translate(-50%, 130%)', opacity: 0 }], { duration: 220, easing: EASE_IN_QUINT, fill: 'forwards' });
      trayWrap.hidden = false; ta.finished.then(() => { if (ui.view !== 'styles') trayWrap.hidden = true; ta.cancel(); }).catch(ignoreAbort);
    }
    const units = viewUnits(from, horiz, sign);
    from.style.marginTop = `${-scrollY}px`;
    from.classList.add('is-leaving');
    const exits = units.map((el, i) => {
      const k = Math.min(i, 5);
      return el.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: tr(-sign * (26 + k * 6)) }], { duration: 150 + k * 14, delay: k * 12, easing: EASE_IN_QUINT, fill: 'forwards' });
    });
    exits.push(from.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 240, easing: EASE_IN_QUINT, fill: 'forwards' }));
    leaving = { el: from, anims: exits };
    title.textContent = TITLES[view];
    afterSwap(view, prev);
    navRun.push(title.animate([{ opacity: 0, transform: tr(sign * 10) }, { opacity: 1, transform: 'none' }], { duration: 380, easing: EASE_OUT_EXPO }));
    navRun.push(to.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, delay: 60, easing: 'ease-out', fill: 'backwards' }));
    viewUnits(to, horiz, sign).forEach((el, i) => {
      const k = Math.min(i, 8);
      navRun.push(el.animate([{ opacity: 0, transform: tr(sign * (40 + k * 4)) }, { opacity: 1, transform: 'none' }], { duration: 420 + k * 14, delay: 70 + k * 24, easing: EASE_OUT_EXPO, fill: 'backwards' }));
    });
    Promise.all(exits.map((a) => a.finished)).then(() => { if (seq === navSeq) dropLeaving(); }).catch(ignoreAbort);
  }
  on(rootEl, 'click', (e) => { const n = e.target.closest('[data-nav]'); if (n) go(n.dataset.nav); });

  /* ---------------- Draft previews ---------------- */
  // HTML drafts render in an iframe with an empty sandbox: no scripts, no same-origin access.
  function previewNode(d) {
    const { w, h } = parseViewport(d.viewport);
    const box = document.createElement('div');
    box.className = 'dv';
    box.style.setProperty('--ar', `${w} / ${h}`);
    const stage = document.createElement('div');
    stage.className = 'dv-stage';
    stage.dataset.base = String(w);
    stage.style.width = `${w}px`;
    stage.style.height = `${h}px`;
    box.appendChild(stage);
    stage.innerHTML = '<span class="dv-wait">正在读取预览…</span>';
    actions.readDraftPreview(d.id).then((pv) => {
      if (!pv) { stage.innerHTML = '<span class="dv-wait">没有可显示的预览</span>'; return; }
      if (pv.kind === 'error') { stage.innerHTML = `<span class="dv-wait">${esc(pv.message)}</span>`; return; }
      stage.innerHTML = '';
      if (pv.kind === 'image') {
        const im = document.createElement('img');
        im.src = pv.dataUrl; im.alt = ''; im.className = 'dv-img';
        stage.appendChild(im);
      } else {
        const fr = document.createElement('iframe');
        fr.setAttribute('sandbox', '');
        fr.setAttribute('aria-hidden', 'true');
        fr.tabIndex = -1;
        fr.title = '';
        fr.srcdoc = pv.html;
        stage.appendChild(fr);
      }
    });
    fitStages(box);
    return box;
  }

  /* ---------------- Overview: drafts ---------------- */
  const slots = [$('#slot-a'), $('#slot-b')];
  let liveSlot = 0; let slotAnims = [];
  function coverInto(slot, d) {
    slot.innerHTML = `<button class="cover" type="button" data-cover aria-label="进画板批注：${esc(d.title)}"></button>`;
    slot.firstChild.appendChild(previewNode(d));
  }
  function syncDraftText() {
    const list = drafts(); const d = list[ui.draftIdx]; if (!d) return;
    $('#d-count').textContent = `${ui.draftIdx + 1} / ${list.length}`;
    $('#d-when').textContent = d.updated_at ? `${ago(d.updated_at)}推送` : '';
    $('#d-title').textContent = d.title;
    $('#d-sub').textContent = [d.batch_title, `方案 ${ui.draftIdx + 1} / ${list.length}`, d.concept ? '概念稿' : ''].filter(Boolean).join(' · ');
    const pins = annsOf(d.id).filter((a) => !a.sent).length; $('#d-pins').textContent = pins ? `${pins} 条` : '还没有';
    $('#d-vp').textContent = vpLabel(d.viewport);
    $('#d-change-row').hidden = !d.page; $('#d-change').textContent = d.page || '';
    $('#pager-dots').innerHTML = list.map((_, i) => `<i class="${i === ui.draftIdx ? 'is-on' : ''}"></i>`).join('');
    $('.pager').hidden = list.length < 2;
  }
  let boxTab = 'ready';
  function renderReadyLink() {
    const r = readyDrafts().length, a = archivedDrafts().length;
    const label = r ? `草稿箱 · 待开发 ${r}` : `草稿箱 ${a}`;
    $$('[data-box-link]').forEach((b) => { b.hidden = r + a === 0; b.querySelector('.t').textContent = label; });
  }
  let coverFor = '';
  function renderDrafts() {
    renderReadyLink();
    const list = drafts();
    $$('[data-draft-dot]').forEach((n) => { n.hidden = list.length === 0; });
    if (!list.length) { coverFor = ''; return; }
    ui.draftIdx = Math.min(ui.draftIdx, list.length - 1);
    const d = list[ui.draftIdx];
    const sig = `${d.id}|${d.updated_at}`;
    if (sig !== coverFor) {
      coverFor = sig;
      slotAnims.forEach((a) => a.cancel()); slotAnims = [];
      coverInto(slots[liveSlot], d);
      slots[liveSlot].removeAttribute('data-idle');
      slots[1 - liveSlot].setAttribute('data-idle', ''); slots[1 - liveSlot].innerHTML = '';
    }
    syncDraftText();
  }
  function stepDraft(dir) {
    const list = drafts(); if (list.length < 2) return;
    slotAnims.forEach((a) => a.finish());
    ui.draftIdx = (ui.draftIdx + dir + list.length) % list.length;
    const d = list[ui.draftIdx];
    const out = slots[liveSlot]; const inn = slots[1 - liveSlot];
    coverInto(inn, d); inn.removeAttribute('data-idle'); coverFor = `${d.id}|${d.updated_at}`;
    liveSlot = 1 - liveSlot; syncDraftText();
    const dx = 48 * dir;
    const aIn = anim(inn, [{ opacity: 0, transform: `translateX(${dx}px) scale(0.985)` }, { opacity: 1, transform: 'none' }], { duration: 460, easing: EASE_OUT, fill: 'both' });
    const aOut = anim(out, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: `translateX(${-dx}px) scale(0.985)` }], { duration: 290, easing: EASE_IN, fill: 'both' }, [{ opacity: 1 }, { opacity: 0 }]);
    const aTxt = anim($('#d-text'), [{ opacity: 0, transform: `translateX(${dir * 10}px)` }, { opacity: 1, transform: 'none' }], { duration: 380, easing: EASE_OUT });
    slotAnims = [aIn, aOut, aTxt];
    Promise.all([aIn.finished, aOut.finished]).then(() => { out.setAttribute('data-idle', ''); out.innerHTML = ''; aIn.cancel(); aOut.cancel(); }).catch(ignoreAbort);
  }
  on($('#draft-prev'), 'click', () => stepDraft(-1));
  on($('#draft-next'), 'click', () => stepDraft(1));
  let swipe = null;
  const track = $('#cover-track');
  on(track, 'pointerdown', (e) => { swipe = { x: e.clientX, y: e.clientY, used: false }; });
  on(track, 'pointerup', (e) => {
    if (!swipe) return;
    const dx = e.clientX - swipe.x;
    if (Math.abs(dx) > 44 && Math.abs(dx) > Math.abs(e.clientY - swipe.y)) { stepDraft(dx < 0 ? 1 : -1); swipe.used = true; }
  });
  on(track, 'click', (e) => {
    const used = swipe && swipe.used; swipe = null;
    if (used) { e.preventDefault(); return; }
    if (e.target.closest('[data-cover]')) openBoard();
  });
  on($('#go-board'), 'click', openBoard);
  function openBoard() { ui.boardIdx = ui.draftIdx; go('canvas'); }

  async function moveDraft(status) {
    const d = drafts()[ui.draftIdx]; if (!d) return;
    if (ui.view === 'canvas' && openId) await closePop(false);
    const slot = slots[liveSlot];
    const up = status === 'ready';
    const out = anim(slot, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: `translateY(${up ? -14 : 14}px) scale(0.98)` }], { duration: 240, easing: EASE_IN, fill: 'forwards' }, [{ opacity: 1 }, { opacity: 0 }]);
    const res = await actions.setDraftStatus([d.id], status);
    await out.finished.catch(ignoreAbort);
    out.cancel();
    if (!res.ok) return;
    coverFor = '';
    render();
    layout(true);
    const left = annsOf(d.id).filter((a) => !a.sent).length;
    const tail = left ? `，还有 ${left} 条批注没发出，撤销后可以先发` : '';
    toast(up ? `「${d.title}」已通过，放进待开发${tail}` : `「${d.title}」已归档${tail}`, () => actions.setDraftStatus([d.id], 'review'));
  }
  on(rootEl, 'click', (e) => { const b = e.target.closest('[data-draft-act]'); if (b) moveDraft(b.dataset.draftAct === 'approve' ? 'ready' : 'archived'); });

  /* ---------------- Ready box ---------------- */
  function renderReady() {
    const ready = readyDrafts(), arch = archivedDrafts();
    $('#bt-ready').textContent = `待开发 ${ready.length}`; $('#bt-archived').textContent = `已归档 ${arch.length}`;
    $$('[data-btab]').forEach((b) => { const sel = b.dataset.btab === boxTab; b.setAttribute('aria-selected', String(sel)); b.tabIndex = sel ? 0 : -1; });
    const isReady = boxTab === 'ready'; const list = isReady ? ready : arch;
    $('#rd-acts').hidden = !isReady;
    $('#rd-list').setAttribute('aria-labelledby', isReady ? 'bt-ready' : 'bt-archived');
    $('#rd-list').innerHTML = list.length ? list.map((d) => `<li class="rd" data-rd="${esc(d.id)}"><span class="rd-thumb" data-rd-thumb="${esc(d.id)}"></span>
      <span style="min-width:0"><strong>${esc(d.title)}</strong><small>${esc([d.page, vpLabel(d.viewport), d.updated_at ? fmtDay(d.updated_at) : ''].filter(Boolean).join(' · '))}</small></span>
      <span class="acts"><button class="chip ${isReady ? 'is-ghost' : ''}" type="button" data-rd-back="${esc(d.id)}">${isReady ? '退回待审' : '恢复到待审'}</button>${isReady ? `<button class="chip" type="button" data-rd-send="${esc(d.id)}">发去开发</button>` : ''}</span></li>`).join('')
      : `<li class="rd"><small>${isReady ? '没有待开发的方案' : '没有归档的方案'}</small></li>`;
    list.forEach((d) => { const t = $(`[data-rd-thumb="${CSS.escape(d.id)}"]`); if (t) t.appendChild(previewNode(d)); });
    $('#rd-send-all').disabled = !list.length;
    $('#rd-send-all').textContent = list.length > 1 ? `全部发去开发（${list.length}）` : '发去开发';
  }
  async function sendReady(list) {
    if (!list.length) return;
    const res = await actions.setDraftStatus(list.map((d) => d.id), 'sent');
    if (res.ok) {
      renderReady();
      if (!readyDrafts().length && openModalEl === MODALS.ready) closeModal();
    }
  }
  on(rootEl, 'click', async (e) => {
    const back = e.target.closest('[data-rd-back]'); const send = e.target.closest('[data-rd-send]');
    if (back) {
      const d = allDrafts().find((x) => x.id === back.dataset.rdBack);
      if (!d) { renderReady(); return; }
      const res = await actions.setDraftStatus([d.id], 'review');
      if (res.ok) { renderReady(); toast(`「${d.title}」回到待审`); }
      return;
    }
    const bt = e.target.closest('[data-btab]'); if (bt) { boxTab = bt.dataset.btab; renderReady(); bt.focus(); return; }
    if (send) sendReady(allDrafts().filter((d) => d.id === send.dataset.rdSend));
  });
  on($('#rd-send-all'), 'click', () => sendReady(readyDrafts()));

  /* ---------------- Overview: review chart ---------------- */
  function reviews(t = ui.track) {
    return (project().review_history || []).filter((r) => r.track === t).map((r) => ({
      s: Math.round((r.score / (r.max_score || 10)) * 100) / 10,
      d: fmtDay(r.updated_at) || `第 ${r.round} 轮`,
      sum: r.summary || '',
      status: r.status || '',
      round: r.round,
      report_path: r.report_path || '',
      dimensions: Array.isArray(r.dimensions) ? r.dimensions : [],
      finding_counts: r.finding_counts && typeof r.finding_counts === 'object' ? r.finding_counts : null,
    }));
  }
  const anyReviews = () => (project().review_history || []).length > 0;
  function miniTip(r, i, list) {
    const prev = list[i - 1]; const delta = prev ? r.s - prev.s : null;
    return esc(`第 ${i + 1} 轮 · ${r.d} · ${r.s.toFixed(1)} 分${delta == null ? '' : `（${delta >= 0 ? '+' : ''}${delta.toFixed(1)}）`}|${r.sum || '没有摘要'}`);
  }
  function barHTML(r, i, list) {
    const isLast = i === list.length - 1;
    const minS = Math.min(...list.map((x) => x.s));
    const cls = isLast ? 'is-focus' : (r.s === minS && list.length > 2 ? 'is-low' : '');
    return `<button type="button" role="listitem" class="bar ${cls}" data-round="${i}" data-tip="${miniTip(r, i, list)}" aria-label="第 ${i + 1} 轮 ${esc(r.d)}，${r.s} 分。打开报告" aria-haspopup="dialog" aria-controls="m-report"><div class="bar-plot"><span class="bar-val">${r.s.toFixed(1)}</span><div class="bar-fill" style="height:${r.s * 10}%"></div></div><div class="bar-lbl">${isLast ? '最新' : `第${i + 1}轮`}<span class="num">${esc(r.d)}</span></div></button>`;
  }
  let barsPinned = true;
  function syncBarsFade() { const sc = $('#bars-old'); sc.classList.toggle('fade-l', sc.scrollLeft > 2); }
  function renderChart(animate) {
    const activeTracks = ['fe', 'eng', 'arch'].filter((k) => reviews(k).length > 0);
    if (!reviews(ui.track).length && activeTracks.length) ui.track = activeTracks[0];
    $('#track-seg').hidden = activeTracks.length < 2;
    $('#track-seg').style.setProperty('--n', String(Math.max(activeTracks.length, 2)));
    $$('#track-seg [data-track]').forEach((b) => {
      const k = b.dataset.track;
      b.hidden = activeTracks.length >= 2 && !activeTracks.includes(k);
      b.setAttribute('aria-pressed', String(k === ui.track));
    });
    syncSlides(animate);
    $('#chart-desc').textContent = `${TRACK[ui.track].src} · 满分 10`;
    const list = reviews();
    const has = list.length > 0;
    $('#bars').hidden = !has; $('#track-empty').hidden = has; $('#open-report').hidden = !has;
    if (!has) { $('#big-stat').textContent = '—'; $('#stat-note').textContent = ''; $('#trend-badge').innerHTML = ''; return; }
    const last = list[list.length - 1];
    $('#big-stat').innerHTML = `${last.s.toFixed(1)}<small>/ 10</small>`;
    $('#stat-note').textContent = last.sum;
    let streak = 0;
    for (let i = list.length - 1; i > 0 && list[i].s > list[i - 1].s; i--) streak++;
    const badge = $('#trend-badge');
    if (streak >= 2) badge.innerHTML = `<span class="sq"></span>连升 ${streak} 轮`;
    else if (list.length > 1) { const diff = last.s - list[list.length - 2].s; badge.innerHTML = `<span class="sq ${diff < 0 ? 'is-amber' : ''}"></span>${diff >= 0 ? '+' : '−'}${Math.abs(diff).toFixed(1)}`; }
    else badge.innerHTML = '<span class="sq"></span>首次';
    const old = list.slice(0, -1); const k = Math.min(old.length, 4);
    const bars = $('#bars');
    bars.classList.toggle('is-solo', !old.length);
    bars.style.setProperty('--k', Math.max(k, 1)); bars.style.setProperty('--kf', `${Math.max(k, 1)}fr`);
    $('#bars-old').innerHTML = old.map((r, i) => barHTML(r, i, list)).join('');
    $('#bars-new').innerHTML = barHTML(last, list.length - 1, list);
    const sc = $('#bars-old'); barsPinned = true; sc.scrollLeft = sc.scrollWidth; syncBarsFade();
    if (animate && !still()) $$('#bars .bar-fill').forEach((f, i, all) => f.animate([{ clipPath: 'inset(100% 0 0 0)' }, { clipPath: 'inset(0 0 0 0)' }], { duration: 420, delay: (i - (all.length - 5)) > 0 ? (i - (all.length - 5)) * 40 : 0, easing: EASE_OUT_EXPO, fill: 'backwards' }));
  }
  if (typeof ResizeObserver === 'function') {
    const ro = new ResizeObserver(() => { const sc = $('#bars-old'); if (barsPinned) sc.scrollLeft = sc.scrollWidth; syncBarsFade(); });
    ro.observe($('#bars-old')); cleanups.push(() => ro.disconnect());
  }
  ['wheel', 'pointerdown', 'keydown'].forEach((ev) => on($('#bars-old'), ev, () => { barsPinned = false; }, { passive: true }));
  on($('#bars-old'), 'scroll', syncBarsFade, { passive: true });
  on($('#bars-old'), 'wheel', (e) => {
    const sc = e.currentTarget; if (sc.scrollWidth <= sc.clientWidth || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    const max = sc.scrollWidth - sc.clientWidth;
    if ((e.deltaY < 0 && sc.scrollLeft <= 0) || (e.deltaY > 0 && sc.scrollLeft >= max)) return;
    e.preventDefault(); sc.scrollLeft += e.deltaY;
  }, { passive: false });
  on($('#track-seg'), 'click', (e) => { const b = e.target.closest('[data-track]'); if (!b || b.dataset.track === ui.track) return; ui.track = b.dataset.track; renderChart(true); });

  let rpIdx = 0;
  let rpReportCache = {};
  function renderReport() {
    const list = reviews(); const r = list[rpIdx]; if (!r) return;
    const prev = list[rpIdx - 1]; const delta = prev ? r.s - prev.s : null;
    const T = TRACK[ui.track];
    const otherTracks = ['fe', 'eng', 'arch'].filter((k) => k !== ui.track && reviews(k).length);
    const other = otherTracks[0] || '';
    const dimsHtml = r.dimensions.length
      ? `<div class="rp-sec"><small>分项维度</small><div class="rp-dims">${r.dimensions.map((dm) => {
        const val = Math.max(0, Math.min(10, Number(dm.score) || 0));
        return `<span>${esc(dm.name)}</span><span class="tr"><i class="${val < 7 ? 'lo' : ''}" style="--v:${val}"></i></span><span class="v num">${val.toFixed(1)}</span>`;
      }).join('')}</div></div>`
      : '';
    const countsEntries = r.finding_counts ? Object.entries(r.finding_counts) : [];
    const countsHtml = countsEntries.length
      ? `<div class="rp-sec"><small>问题分布</small><ul class="rp-list">${countsEntries.map(([k, v]) => `<li><span class="sev ${/block|high|crit|must/i.test(k) ? 'must' : ''}">${esc(k)}</span><span>${esc(String(v))} 项</span></li>`).join('')}</ul></div>`
      : '';
    const rpKey = `${ws()}:${r.report_path}`;
    const loadedRep = r.report_path ? rpReportCache[rpKey] : null;
    const reportSec = r.report_path
      ? `<div class="rp-sec"><small>完整报告 · ${esc(r.report_path)}</small>${
        loadedRep
          ? (loadedRep.error
            ? `<p class="status is-err">${esc(loadedRep.error)}</p>`
            : `<pre class="rp-pre">${esc(loadedRep.content || '')}</pre>${loadedRep.truncated ? '<small>已按 256 KiB 截断显示</small>' : ''}`)
          : '<div><button class="chip" type="button" id="rp-full">查看完整报告</button></div>'
      }</div>`
      : '';
    $('#rp-box').innerHTML = `
      <div class="rp-head">
        <div class="k"><span>${esc(projName())}</span><span>·</span><span>${T.name}</span><span>·</span><span>${T.src}</span>${other ? `<button class="rp-switch" type="button" id="rp-switch" data-next-track="${other}" style="margin-left:auto">看${TRACK[other].name}</button>` : ''}</div>
        <div style="min-width:0"><h2 id="rp-title">第 ${rpIdx + 1} 轮 · ${esc(r.d)}</h2><p class="lead">${esc(r.sum || '这一轮没有写摘要')}</p></div>
        <div class="rp-score">${r.s.toFixed(1)}<small> / 10</small><em class="${delta == null ? '' : delta >= 0 ? 'up' : 'down'}">${delta == null ? '首次评审' : `比上轮 ${delta >= 0 ? '+' : '−'}${Math.abs(delta).toFixed(1)}`}</em></div>
      </div>
      ${dimsHtml}${countsHtml}${reportSec}
      ${project().modules?.includes('structure') ? `<button class="city-score" type="button" data-city-open>${citySummary(project().structure, false)}</button>` : ''}
      <div class="rp-foot">
        <div class="nav"><button class="chip is-ghost" type="button" data-rp-step="-1" ${rpIdx === 0 ? 'disabled' : ''}>← 上一轮</button><button class="chip is-ghost" type="button" data-rp-step="1" ${rpIdx === list.length - 1 ? 'disabled' : ''}>下一轮 →</button></div>
        <div class="nav">${rpIdx === list.length - 1 && r.status !== 'pass' && r.sum ? '<button class="chip is-primary" type="button" id="rp-fix">让助手处理</button>' : ''}<button class="icon-btn x-btn" type="button" aria-label="关闭" data-close><svg class="ic ic-sm" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>
      </div>`;
  }
  function openReport(i, trigger) { rpIdx = i; renderReport(); hideTip(); openModal('report', trigger); }
  on(rootEl, 'click', async (e) => {
    const b = e.target.closest('#bars .bar'); if (b) { openReport(+b.dataset.round, b); return; }
    if (e.target.closest('#open-report')) { openReport(reviews().length - 1, e.target.closest('#open-report')); return; }
    const st = e.target.closest('[data-rp-step]');
    if (st) { rpIdx = Math.max(0, Math.min(reviews().length - 1, rpIdx + +st.dataset.rpStep)); renderReport(); const again = $(`[data-rp-step="${st.dataset.rpStep}"]`); (again.disabled ? $('#rp-box [data-close]') : again).focus(); return; }
    const sw = e.target.closest('#rp-switch');
    if (sw) { ui.track = sw.dataset.nextTrack || 'eng'; renderChart(true); rpIdx = reviews().length - 1; renderReport(); $('#rp-switch')?.focus(); return; }
    if (e.target.closest('#rp-full')) {
      const r = reviews()[rpIdx]; if (!r || !r.report_path) return;
      const btn = $('#rp-full'); if (btn) { btn.disabled = true; btn.textContent = '读取中…'; }
      const res = await actions.getReviewReport(r.report_path);
      rpReportCache[`${ws()}:${r.report_path}`] = res?.ok
        ? { content: res.content || '', truncated: Boolean(res.truncated) }
        : { error: res?.error || '读取报告失败。' };
      renderReport();
      return;
    }
    if (e.target.closest('#rp-fix')) {
      const r = reviews()[rpIdx];
      sendToChat(`[MAUS Studio 评审欠缺项]\n项目：${ws()}\n类型：${TRACK[ui.track].name}（第 ${rpIdx + 1} 轮，${r.d}，${r.s} 分）\n评审摘要：${r.sum}\n请先列出要改的地方给我确认，再动手。`, '评审欠缺项');
    }
  });

  /* ---------------- Overview: projects ---------------- */
  function verifyText(v) {
    if (!v || v.status === 'unknown') return ['还没有验收记录', 'is-idle'];
    if (v.status === 'pass') return [`验收通过 ${v.passed}/${v.passed + v.failed}`, ''];
    return [`验收未过：${v.top_failure || `${v.failed} 项`}`, 'is-amber'];
  }
  let citySignature = '';
  function renderProjects() {
    const list = D().saved_projects || [];
    $('#proj-count').textContent = `${list.length} 个`;
    $('#proj-list').innerHTML = list.length ? list.map((p) => {
      const [meta, cls] = p.exists === false ? ['目录不存在', 'is-amber'] : verifyText(p.verify_summary);
      return `<li><button class="proj" type="button" data-proj="${esc(p.workspace_path)}" aria-current="${p.workspace_path === ws()}">
      <span class="sq ${cls}"></span>
      <span class="proj-name">${esc(p.name || baseName(p.workspace_path))}<small>${esc([p.package_label, ...(p.harnesses || [])].filter(Boolean).join(' · '))}</small></span><span class="proj-meta">${esc(meta)}</span></button></li>`;
    }).join('') : `<li class="status">还没有登记项目。在对话里运行 ${q(shortcut('-onboarding', 'maus'))} 登记当前仓库</li>`;
    const pr = project();
    $('#upgrade').hidden = !(pr.loaded && pr.legacy_layout);
    if (pr.modules?.includes('structure')) {
      const signature = JSON.stringify([ws(),pr.structure]);
      if (citySignature !== signature) {
        citySignature = signature;
        $('#city-card').innerHTML = citySummary(pr.structure, true);
      }
    }
    if (openModalEl === MODALS.city) {
      if (city.workspace !== ws() || !pr.modules?.includes('structure')) closeModal(true);
      else city.update(pr.structure);
    }
    const v = pr.verify_summary;
    const vr = $('#verify-row');
    vr.hidden = !pr.loaded || !v || v.status === 'unknown';
    if (!vr.hidden) {
      $('#verify-num').textContent = v.status === 'pass' ? `${v.passed} 项全过` : `${v.failed} 项没过`;
      $('#verify-when').textContent = v.updated_at ? ` · ${fmtDay(v.updated_at)}` : '';
      $('#verify-fix').hidden = v.status === 'pass';
    }
    const sel = $('#ws-select');
    const opts = list.map((x) => `<option value="${esc(x.workspace_path)}">${esc(x.name || baseName(x.workspace_path))}</option>`);
    if (ws() && !list.some((x) => x.workspace_path === ws())) opts.unshift(`<option value="${esc(ws())}">${esc(baseName(ws()))}</option>`);
    sel.innerHTML = opts.join('') || '<option value="">未选项目</option>';
    sel.value = ws();
    $('#ws-ava').textContent = initials(projName());
    const rm = pr.rollback_metrics || {};
    const imp = pr.impossible_tasks || {};
    const qr = $('#quality-row');
    if (qr) {
      const rbTotal = (rm.revert_count || 0) + (rm.fixup_count || 0);
      const hasOpenImp = (imp.open_count || 0) > 0;
      const hasAlert = Boolean(pr.loaded && (rbTotal > 0 || hasOpenImp));
      qr.hidden = !hasAlert;
      const qBtn = $('#open-quality');
      if (qBtn) qBtn.hidden = !hasAlert;
      if (hasAlert) {
        const parts = [];
        if (rbTotal > 0 && typeof rm.rollback_rate === 'number') {
          parts.push(`近 ${rm.total_commits} 次提交回滚 <strong>${Math.round(rm.rollback_rate * 100)}%</strong>（${rm.revert_count || 0} 回滚 / ${rm.fixup_count || 0} 返工）`);
        }
        if (hasOpenImp) parts.push(`待重测 <strong>${imp.open_count} 项</strong>`);
        $('#quality-summary').innerHTML = parts.join(' · ');
      }
    }
  }
  function renderQualityModal() {
    const box = $('#ql-box'); if (!box) return;
    const pr = project();
    const rm = pr.rollback_metrics || {};
    const imp = pr.impossible_tasks || {};
    const rbText = rm.status && rm.status !== 'unknown'
      ? `回滚 ${(Number(rm.rollback_rate || 0) * 100).toFixed(1)}%（回滚 ${rm.revert_count || 0} / 返工 ${rm.fixup_count || 0}，统计最近 ${rm.total_commits || 0} 次非合并提交）`
      : '当前仓库暂无可统计的非合并提交记录';
    const evRows = (rm.recent_events || []).map((ev) => (
      `<li><span class="sev ${ev.kind === 'revert' ? 'must' : ''}">${esc(ev.kind === 'revert' ? '回滚' : '返工')}</span><span class="mono">${esc(ev.short || '')}</span><span>${esc(ev.subject || '')}</span></li>`
    )).join('');
    const impItems = imp.items || [];
    const impRows = impItems.length
      ? impItems.map((it) => `<li><span class="sev ${it.status === 'open' ? 'must' : ''}">${it.status === 'open' ? '待攻克' : '已通过'}</span><span><strong>${esc(it.title)}</strong>${it.blocker ? ` — ${esc(it.blocker)}` : ''}${it.repro ? `（复现：<code>${esc(it.repro)}</code>）` : ''}</span></li>`).join('')
      : '<li class="status">暂无待模型升级重测项（docs/spec/impossible.md 为空或未触发能力上限）</li>';
    box.innerHTML = `
      <div class="plane-head" style="align-items:flex-start;flex-wrap:nowrap">
        <div><h2 id="ql-title">真质量与重测档案 · ${esc(projName())}</h2><p class="lead">${esc(rbText)}</p></div>
        <button class="icon-btn x-btn" type="button" aria-label="关闭" data-close><svg class="ic ic-sm" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>
      </div>
      ${evRows ? `<div class="rp-sec"><small>近期回滚 / 返工提交</small><ul class="rp-list">${evRows}</ul></div>` : ''}
      <div class="rp-sec"><small>待攻克档案 · ${esc(imp.path || 'docs/spec/impossible.md')}</small><ul class="rp-list">${impRows}</ul></div>
      <div class="modal-acts">${(imp.open_count || 0) > 0 ? '<button class="chip is-primary" type="button" id="ql-retest">让助手重测待攻克项</button>' : ''}</div>`;
  }
  on($('#open-quality'), 'click', (e) => { renderQualityModal(); openModal('quality', e.currentTarget); });
  let promptAuditCache = {};
  let cityTab = 'code';
  const PA_VERDICT = { ordered: '拓扑有序（无环）', independent: '独立无引用', tangled: '存在循环跳转（SCC）', bloated: '传递上下文过载', empty: '未发现提示词文件' };
  function renderCityPromptPane(loading = false) {
    const box = $('#city-prompt-pane'); if (!box) return;
    const rec = promptAuditCache[ws()];
    const betaBanner = '<div class="beta-banner"><span class="beta-tag">Beta</span><span>学术研究验证中（实证跑通前仅供参考）；README 与文档默认排除，可在 <code>.maus/promptignore</code> 补充。</span></div>';
    if (loading || !rec) {
      box.innerHTML = `${betaBanner}<p class="lead">正在扫描提示词引用拓扑与传递 Token…</p>`;
      return;
    }
    if (!rec.ok) {
      box.innerHTML = `${betaBanner}<p class="status is-err">${esc(rec.error || '当前项目未开启提示词审计')}</p>`;
      return;
    }
    const a = rec.audit || {};
    const cycHtml = (a.cycles || []).length
      ? `<div class="rp-sec"><small>循环跳转环（Tarjan SCC）</small><ul class="rp-list">${a.cycles.map((c) => `<li><span class="sev must">循环</span><span>${esc(c.join(' ↔ '))}</span></li>`).join('')}</ul></div>`
      : '';
    const orphHtml = (a.orphans || []).length
      ? `<div class="rp-sec"><small>孤立节点（无上游入口引用）</small><ul class="rp-list">${a.orphans.map((o) => `<li><span class="sev">孤立</span><code>${esc(o)}</code></li>`).join('')}</ul></div>`
      : '';
    const fanHtml = (a.fanout_overload || []).length
      ? `<div class="rp-sec"><small>扇出过载（超出路由阈值）</small><ul class="rp-list">${a.fanout_overload.map((f) => `<li><span class="sev">扇出 ${f.out_degree}/${f.limit}</span><code>${esc(f.path)}</code></li>`).join('')}</ul></div>`
      : '';
    const sharedEntries = Object.entries(a.shared_state_coupling || {});
    const sharedHtml = sharedEntries.length
      ? `<div class="rp-sec"><small>共享可变状态耦合</small><ul class="rp-list">${sharedEntries.map(([tok, files]) => `<li><code>${esc(tok)}</code><span>${files.length} 个文件共用</span></li>`).join('')}</ul></div>`
      : '';
    const rowsHtml = (a.nodes || []).slice(0, 25).map((n) => (
      `<li class="pa-row"><span class="sev">${esc(n.kind)}</span><code class="pa-path">${esc(n.path)}</code><span class="mono pa-num">T=${n.tokens} · T_eff=${n.effective_tokens} · in ${n.in_degree}/out ${n.out_degree}</span></li>`
    )).join('');
    const ignoredTip = ` · 已忽略 ${a.ignored_count || 0} 份文档${a.promptignore_exists ? '（含 .maus/promptignore）' : ''}`;
    box.innerHTML = `
      ${betaBanner}
      <p class="lead">${esc(PA_VERDICT[a.verdict] || a.verdict || '')} · 评分 ${a.score == null ? '—' : `${a.score} / 10`} · ${a.file_count || 0} 份文件 · ${a.edge_count || 0} 条引用 · 总 T(v)=${a.total_tokens || 0} · 最大 T_eff=${a.max_effective_tokens || 0}${esc(ignoredTip)}</p>
      <p class="status">${esc(a.methodology_note || '')}</p>
      ${cycHtml}${fanHtml}${orphHtml}${sharedHtml}
      <div class="rp-sec"><small>节点上下文加载排行（按传递 T_eff）</small><ul class="dbg-list">${rowsHtml}</ul></div>
      <div class="modal-acts"><button class="chip is-ghost" type="button" id="pa-copy-md">复制 Markdown 报告</button><button class="chip is-primary" type="button" id="pa-rerun">重新审计</button></div>`;
  }
  async function loadPromptAudit() {
    renderCityPromptPane(true);
    const res = await actions.runPromptAudit();
    promptAuditCache[ws()] = res || { ok: false, error: '审计失败' };
    renderCityPromptPane(false);
  }
  function setCityTab(nextTab = 'code') {
    const allowPrompt = Boolean(project().prompt_audit_enabled);
    cityTab = (nextTab === 'prompt' && allowPrompt) ? 'prompt' : 'code';
    const tabs = $('#city-tabs');
    if (tabs) {
      tabs.hidden = !allowPrompt;
      $$('[data-city-tab]', tabs).forEach((b) => {
        const onTab = b.dataset.cityTab === cityTab;
        b.setAttribute('aria-selected', String(onTab));
        b.classList.toggle('is-on', onTab);
      });
    }
    const grid = $('#m-city .city-grid');
    const pane = $('#city-prompt-pane');
    const runBtn = $('#structure-run');
    if (grid) grid.hidden = cityTab === 'prompt';
    if (runBtn) runBtn.hidden = cityTab === 'prompt';
    if (pane) pane.hidden = cityTab !== 'prompt';
    if (cityTab === 'prompt') {
      if (promptAuditCache[ws()]?.ok) renderCityPromptPane(false);
      else loadPromptAudit();
    }
  }
  on($('#city-tabs'), 'click', (e) => {
    const b = e.target.closest('[data-city-tab]');
    if (b) setCityTab(b.dataset.cityTab);
  });
  on(rootEl, 'click', async (e) => {
    if (e.target.closest('#pa-rerun')) { await loadPromptAudit(); return; }
    if (e.target.closest('#pa-copy-md')) {
      const md = promptAuditCache[ws()]?.markdown || '';
      if (!md) return;
      try { await navigator.clipboard.writeText(md); toast('已复制提示词公理 Markdown 报告'); } catch { openCopy('复制提示词审计报告', md); }
    }
  });
  on(rootEl, 'click', (e) => {
    if (!e.target.closest('#ql-retest')) return;
    const imp = project().impossible_tasks || {};
    const names = (imp.items || []).filter((x) => x.status === 'open').map((x) => `- ${x.title}`).join('\n');
    sendToChat(`[MAUS 待攻克重测]\n项目：${ws()}\n请读取 ${imp.path || 'docs/spec/impossible.md'} 并逐项复测以下当前为 open 的任务；通过后将对应条目 status 改为 retested-pass：\n${names}`, '重测待攻克项');
  });
  on(rootEl, 'click', (e) => {
    const b = e.target.closest('[data-proj]'); if (!b) return;
    if (b.dataset.proj !== ws()) actions.selectProject(b.dataset.proj);
  });
  on($('#ws-select'), 'change', (e) => { if (e.target.value && e.target.value !== ws()) actions.selectProject(e.target.value); });
  on($('#upgrade-go'), 'click', () => sendToChat(`${shortcut('-upgrade')} 请帮我把项目「${ws()}」从旧版 MAUS 升级到新版外置裁判与 .maus/ 配置（先只读预览变动，等我确认后再执行）。`, '升级请求'));
  on($('#verify-fix'), 'click', () => {
    const v = project().verify_summary || {};
    sendToChat(`[MAUS 验收未过]\n项目：${ws()}\n最近一次验收有 ${v.failed} 项没过，第一项是「${v.top_failure}」。请重新跑验收，查出原因后先告诉我打算怎么修。`, '验收修复请求');
  });

  /* ---------------- Overview: pending ---------------- */
  const habitKind = (trigger) => (trigger === 'ui' ? 'fe' : 'eng');
  function candidates() { return D().spokesperson?.candidates || D().habits?.candidates || []; }
  function todos() {
    const out = [];
    const r = readyDrafts();
    if (r.length) out.push({ id: 'ready', icon: 'send', title: `${r.length} 份方案已通过`, sub: '等你发去开发', yes: '发去开发', no: '查看' });
    candidates().slice(0, 3).forEach((c) => out.push({ id: `cand:${c.id}`, icon: 'spark', title: `新习惯观察${c.seen_count ? ` ${c.seen_count}/3` : ''}`, sub: c.rule, yes: '采纳', no: '忽略' }));
    const live = D().live_session || {};
    if (live.workspace_path && !live.is_registered && !ui.skipTodos.has(`live:${live.workspace_path}`)) {
      out.push({ id: `live:${live.workspace_path}`, icon: 'plus', title: live.name || baseName(live.workspace_path), sub: '正在对话中，还没登记进 Studio', yes: '登记', no: '稍后' });
    }
    const dbg = D().debug_log || {};
    if ((dbg.open_count || 0) > 0) {
      const latest = (dbg.entries || [])[(dbg.entries || []).length - 1] || {};
      out.push({ id: 'debug-log', icon: 'spark', title: `发现 ${dbg.open_count} 条 MAUS 诊断记录`, sub: latest.summary || '本地留存的 MAUS 工具/门禁异常证据', yes: '查看并上报', no: '清空' });
    }
    return out;
  }
  function renderTodos() {
    const list = todos();
    $('#pend-count').textContent = `${list.length} 项`;
    $('#todo-list').innerHTML = list.map((t) => `<li class="todo" data-todo="${esc(t.id)}"><div class="todo-in"><div class="todo-row">
      <span class="todo-ico">${ICON[t.icon]}</span>
      <div class="todo-text"><strong>${esc(t.title)}</strong><span>${esc(t.sub)}</span>
      <div class="todo-acts"><button class="chip is-primary" type="button" data-resolve="${esc(t.id)}" data-yes="1">${t.yes}</button><button class="chip is-ghost" type="button" data-resolve="${esc(t.id)}">${t.no}</button></div></div></div></div></li>`).join('');
  }
  on(rootEl, 'click', async (e) => {
    const b = e.target.closest('[data-resolve]'); if (!b) return;
    const id = b.dataset.resolve; const yes = !!b.dataset.yes;
    if (id === 'ready') { if (yes) sendReady(readyDrafts()); else { boxTab = 'ready'; renderReady(); openModal('ready', b); } return; }
    if (id === 'debug-log') { if (yes) { renderDebugModal(); openModal('debug', b); } else { await actions.clearDebugEvents(''); } return; }
    if (id.startsWith('cand:')) { await actions.resolveHabitCandidate(yes ? 'accept' : 'dismiss', id.slice(5)); return; }
    if (id.startsWith('live:')) {
      if (yes) await actions.bindLiveSession(id.slice(5));
      else { ui.skipTodos.add(id); renderTodos(); layout(true); }
    }
  });

  /* ---------------- Overview: backup card ---------------- */
  function activeHabitCount() {
    const g = (D().habits?.habits || []).filter((h) => h.enabled !== false).length;
    return g + (D().project_habits?.habits || []).length;
  }
  function renderBackupCard() {
    $('#m-learn').textContent = LEARN[D().spokesperson?.learning_mode || 'unset'] || '未设置';
    $('#m-tools').textContent = `${connectedTools().length} 个`;
    $('#m-habit-n').textContent = `${activeHabitCount()} 条`;
    $('#m-packs').textContent = `${packs().length} 套`;
  }

  /* ---------------- Overview: packing layout + FLIP ---------------- */
  const MOD_EL = Object.fromEntries($$('[data-mod]').map((el) => [el.dataset.mod, el]));
  function present() {
    return { drafts: drafts().length > 0, chart: anyReviews(), city: project().modules?.includes('structure'), projects: true, pending: todos().length > 0, backup: true };
  }
  function plan() {
    const has = present();
    if (mqNarrow.matches) {
      const order = ['drafts', 'pending', 'chart', 'city', 'projects', 'backup'].filter((m) => has[m]);
      return { cols: 1, items: order.map((m) => [m, 1]) };
    }
    const wide = !mqMid.matches;
    const cols = wide ? 12 : 6;
    const pref = wide ? { drafts: 5, chart: 7, city: has.pending ? 3 : 5, projects: has.city && has.pending ? 3 : 4, pending: 3, backup: 3 } : { drafts: 6, chart: 6, city: 3, projects: 3, pending: 3, backup: 3 };
    const order = ['drafts', 'chart', 'city', 'projects', 'pending', 'backup'].filter((m) => has[m]);
    const rows = []; let row = []; let used = 0;
    order.forEach((m) => { const s = Math.min(pref[m], cols); if (used + s > cols) { rows.push(row); row = []; used = 0; } row.push([m, s]); used += s; });
    if (row.length) rows.push(row);
    rows.forEach((r) => {
      const total = r.reduce((a, [, s]) => a + s, 0);
      let left = cols - total;
      r.forEach((it) => { const add = Math.floor(left * it[1] / total); it[1] += add; });
      left = cols - r.reduce((a, [, s]) => a + s, 0);
      for (let i = r.length - 1; left > 0; i = (i - 1 + r.length) % r.length) { r[i][1]++; left--; }
    });
    return { cols, items: rows.flat() };
  }
  function applyPlan(p) {
    $('#ov').style.setProperty('--cols', p.cols);
    const want = new Set(p.items.map(([m]) => m));
    Object.entries(MOD_EL).forEach(([m, el]) => { el.hidden = !want.has(m); });
    p.items.forEach(([m, s], i) => { MOD_EL[m].style.gridColumn = `span ${s}`; MOD_EL[m].style.order = i; });
  }
  let layoutBusy = Promise.resolve();
  let flipAnims = [];
  function layout(animate) {
    layoutBusy = layoutBusy.then(() => doLayout(animate)).catch(ignoreAbort);
    return layoutBusy;
  }
  async function doLayout(animate) {
    flipAnims.forEach((a) => a.finish()); flipAnims = [];
    const p = plan();
    const want = new Set(p.items.map(([m]) => m));
    const shown = Object.keys(MOD_EL).filter((m) => !MOD_EL[m].hidden);
    const leavingMods = shown.filter((m) => !want.has(m));
    const entering = [...want].filter((m) => MOD_EL[m].hidden);
    if (!animate || ui.view !== 'home' || (!leavingMods.length && !entering.length)) { applyPlan(p); return; }
    if (still()) {
      await Promise.all(leavingMods.map((m) => MOD_EL[m].animate([{ opacity: 1 }, { opacity: 0 }], { duration: 140, fill: 'forwards' }).finished));
      applyPlan(p);
      leavingMods.forEach((m) => MOD_EL[m].getAnimations().forEach((a) => a.cancel()));
      [...want].forEach((m) => MOD_EL[m].animate([{ opacity: 0.4 }, { opacity: 1 }], { duration: 160 }));
      return;
    }
    await Promise.all(leavingMods.map((m) => MOD_EL[m].animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(0.96)' }], { duration: 220, easing: EASE_IN, fill: 'forwards' }).finished));
    const stay = [...want].filter((m) => !entering.includes(m));
    const first = Object.fromEntries(stay.map((m) => [m, MOD_EL[m].getBoundingClientRect()]));
    applyPlan(p);
    leavingMods.forEach((m) => MOD_EL[m].getAnimations().forEach((a) => a.cancel()));
    stay.forEach((m) => {
      const el = MOD_EL[m]; const a = first[m]; const b = el.getBoundingClientRect();
      const dx = a.left - b.left; const dy = a.top - b.top;
      if (Math.abs(dx) < 1 && Math.abs(dy) < 1 && Math.abs(a.width - b.width) < 1 && Math.abs(a.height - b.height) < 1) return;
      flipAnims.push(el.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: 'none' }], { duration: 620, easing: EASE_BOUNCE }));
      const gw = Math.max(0, b.width - a.width); const gh = Math.max(0, b.height - a.height);
      if (gw > 1 || gh > 1) flipAnims.push(el.animate([{ clipPath: `inset(0px ${gw}px ${gh}px 0px round 20px)` }, { clipPath: 'inset(0px 0px 0px 0px round 20px)' }], { duration: 520, easing: EASE_OUT }));
    });
    entering.forEach((m, i) => flipAnims.push(MOD_EL[m].animate([{ opacity: 0, transform: 'scale(0.96)' }, { opacity: 1, transform: 'none' }], { duration: 460, delay: 120 + i * 50, easing: EASE_BOUNCE, fill: 'backwards' })));
    await Promise.all(flipAnims.map((a) => a.finished.catch(ignoreAbort)));
  }
  [mqNarrow, mqMid].forEach((mq) => on(mq, 'change', () => layout(false)));

  /* ---------------- Style gallery ---------------- */
  const q = (key) => CSS.escape(key);
  const sourceLabel = (p) => (p.source === 'personal' ? '个人' : '内置');
  function cardTag(p) {
    const cat = (p.tags?.category || [])[0];
    return [sourceLabel(p), cat].filter(Boolean).join(' · ');
  }
  let galleryFor = '';
  function renderGallery() {
    const list = packs();
    const sig = list.map((p) => `${packKeyOf(p)}|${p.name}|${p.updated_at || ''}`).join(',') + root.dataset.theme;
    if (sig === galleryFor) { list.forEach((p) => refreshCard(packKeyOf(p))); return; }
    galleryFor = sig;
    const box = $('#gallery');
    if (!list.length) { box.innerHTML = `<p class="status">风格库是空的。在对话里运行 ${q(shortcut('-new-style', 'maus'))}，从网址或截图提取一套风格</p>`; return; }
    box.innerHTML = list.map((p) => {
      const key = packKeyOf(p); const sel = ui.picks.includes(key);
      const sw = packSwatches(p, root.dataset.theme);
      return `<article class="sc" data-sid="${esc(key)}">
        <div class="sc-art" aria-hidden="true"><span class="sc-tag">${esc(cardTag(p))}</span><span class="sc-name">${esc(p.name || p.id)}</span></div>
        <span class="sc-glow" style="--glow:${sw[2]}73"></span>
        <button class="sc-open" type="button" data-detail="${esc(key)}" aria-label="查看「${esc(p.name || p.id)}」完整说明" aria-haspopup="dialog" aria-controls="m-style"></button>
        ${sel ? `<span class="sc-check" aria-hidden="true">${ICON.check}</span>` : ''}
        <div class="sc-detail"><strong>${esc(p.name || p.id)}</strong><p>${esc(p.plain_summary || '')}</p>
          <div class="row"><span class="sws">${sw.map((c) => `<i style="background:${c}"></i>`).join('')}</span>
          <span class="acts"><button class="chip is-ghost" type="button" data-detail="${esc(key)}" aria-haspopup="dialog" aria-controls="m-style">详情</button>
          <button class="chip ${sel ? '' : 'is-primary'}" type="button" data-pick="${esc(key)}">${sel ? '移出' : '选入'}</button></span></div>
        </div></article>`;
    }).join('');
    list.forEach((p) => {
      const art = $(`.sc[data-sid="${q(packKeyOf(p))}"] .sc-art`);
      if (art) art.prepend(thumbNode(p, { theme: root.dataset.theme }));
    });
  }
  function swOf(key) { const p = packBy(key); return p ? packSwatches(p, root.dataset.theme) : ['#ccc', '#333', '#4f54e0']; }
  function chipHTML(key, waiting) {
    return `<span class="t-chip" data-chip="${esc(key)}"><span class="sw">${swOf(key).map((c) => `<i class="${waiting ? 'is-wait' : ''}" style="background:${c}"></i>`).join('')}</span><span class="nm">${esc(packName(key))}</span><button type="button" aria-label="移出 ${esc(packName(key))}" data-unpick="${esc(key)}">${ICON.x}</button></span>`;
  }
  const flying = new Set();
  function renderTray() {
    $('#tray-count').textContent = ui.picks.length;
    $('#tray-chips').innerHTML = ui.picks.map((k) => chipHTML(k, flying.has(k))).join('');
  }
  function showTray() {
    if (trayWrap.classList.contains('is-on')) return null;
    trayWrap.classList.add('is-on');
    if (still()) return null;
    return trayWrap.animate([{ transform: 'translate(-50%, 130%)' }, { transform: 'translate(-50%, -6px)', offset: 0.7 }, { transform: 'translate(-50%, 0)' }], { duration: 520, easing: EASE_OUT });
  }
  function hideTray() { trayWrap.classList.remove('is-on'); }
  trayWrap.hidden = true;
  function refreshCard(key) {
    const card = $(`.sc[data-sid="${q(key)}"]`); if (!card) return;
    const sel = ui.picks.includes(key);
    const btn = card.querySelector('[data-pick]');
    btn.textContent = sel ? '移出' : '选入'; btn.classList.toggle('is-primary', !sel);
    let chk = card.querySelector('.sc-check');
    if (sel && !chk) { card.insertAdjacentHTML('beforeend', `<span class="sc-check" aria-hidden="true">${ICON.check}</span>`); chk = card.querySelector('.sc-check'); anim(chk, [{ transform: 'scale(0.6)', opacity: 0 }, { transform: 'scale(1)', opacity: 1 }], { duration: 300, easing: EASE_OUT }); }
    if (!sel && chk) chk.remove();
    if (detailId === key) syncDetailBtn();
  }
  function savePicks() { lsSet('maus-studio-picks', ui.picks); }
  function trayAbsorb() {
    anim($('#tray'), [{ transform: 'scale(1)' }, { transform: 'scale(1.015)', offset: 0.35 }, { transform: 'scale(1)' }], { duration: 460, easing: EASE_OUT }, [{ opacity: 0.85 }, { opacity: 1 }]);
    if (!still()) $('#tray-sweep').animate([{ transform: 'skewX(-20deg) translateX(-120%)', opacity: 1 }, { transform: 'skewX(-20deg) translateX(320%)', opacity: 1 }], { duration: 700, easing: 'ease-out' });
    anim($('#tray-count'), [{ transform: 'scale(1)' }, { transform: 'scale(1.2)', offset: 0.4 }, { transform: 'scale(1)' }], { duration: 360, easing: EASE_BOUNCE });
  }
  function spark(x, y, c) {
    const d = document.createElement('i'); d.className = 'spark'; d.style.background = c; rootEl.appendChild(d);
    const dx = (Math.random() - 0.5) * 16, dy = 6 + Math.random() * 12;
    d.animate([{ transform: `translate(${x - 2.5}px, ${y - 2.5}px) scale(1)`, opacity: 0.65 }, { transform: `translate(${x - 2.5 + dx}px, ${y - 2.5 + dy}px) scale(0.2)`, opacity: 0 }], { duration: 460, easing: EASE_OUT, fill: 'forwards' }).finished.then(() => d.remove(), () => d.remove());
  }
  function trail(el, colors, a) {
    let n = 0, last = 0;
    const tick = (t) => {
      if (a.playState === 'finished' || a.playState === 'idle' || n > 16) return;
      if (t - last > 36) { last = t; const r = el.getBoundingClientRect(); if (r.width > 0) spark(r.left + r.width / 2, r.top + r.height / 2, colors[n % colors.length]); n++; }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }
  // Pick: the card lifts out like a drawn card, flips, then shrinks and dives into the tray.
  function pick(key) {
    if (ui.picks.includes(key) || !packBy(key)) return;
    const sw = swOf(key);
    const card = ui.view === 'styles' ? $(`.sc[data-sid="${q(key)}"]`) : null;
    const art = card && card.querySelector('.sc-art');
    const animated = !still() && !!art;
    const r0 = animated ? art.getBoundingClientRect() : null;
    if (animated) flying.add(key);
    ui.picks.push(key); savePicks(); renderTray(); refreshCard(key);
    if (prep) prep.touched = true;
    const entry = showTray();
    const chip = $(`[data-chip="${q(key)}"]`);
    const chips = $('#tray-chips'); chips.scrollLeft = chips.scrollWidth;
    if (!animated) { anim(chip, [{ opacity: 0 }, { opacity: 1 }], { duration: 160 }); return; }
    const w = r0.width, h = r0.height;
    const B = 110, k0 = w / B, bh = h / k0;
    const fc = document.createElement('div'); fc.className = 'fly-card';
    Object.assign(fc.style, { width: `${B}px`, height: `${bh}px`, transform: `translate(${r0.left}px, ${r0.top}px) scale(${k0})` });
    fc.innerHTML = `<div class="fc"><div class="face back" style="--bk:${sw[2]}"></div></div>`;
    const front = document.createElement('div'); front.className = 'face front';
    front.style.background = `linear-gradient(135deg, ${sw[0]} 0 58%, ${sw[2]} 58% 100%)`;
    fc.firstChild.prepend(front);
    rootEl.appendChild(fc);
    const T = (x, y, k) => `translate(${x}px, ${y}px) scale(${k})`;
    const sA = Math.min(0.62, 160 / w);
    const xA = r0.left + w * (1 - sA) / 2, yA = r0.top + h * (1 - sA) / 2 - 34;
    const lift = fc.animate([{ transform: T(r0.left, r0.top, k0) }, { transform: T(xA, yA, sA * k0) }], { duration: 480, easing: EASE_OUT, fill: 'forwards' });
    const spin = fc.firstChild.animate([{ transform: 'rotateY(0deg)' }, { transform: 'rotateY(420deg) rotateZ(-5deg)', offset: 0.55 }, { transform: 'rotateY(720deg)' }], { duration: 560, easing: 'cubic-bezier(0.25, 0.7, 0.3, 1)', fill: 'forwards' });
    art.animate([{ transform: 'scale(1)' }, { transform: 'scale(0.97)', offset: 0.3 }, { transform: 'scale(1)' }], { duration: 480, easing: EASE_OUT });
    Promise.all([lift.finished, spin.finished, entry ? entry.finished : null]).then(() => {
      const swr = chip.querySelector('.sw').getBoundingClientRect();
      const sT = 22 / bh;
      const xT = swr.left + swr.width / 2 - (B * sT) / 2, yT = swr.top + swr.height / 2 - (bh * sT) / 2;
      const side = xT >= xA ? -1 : 1;
      const xM = xA + (xT - xA) * 0.35 + side * 40, yM = yA + (yT - yA) * 0.4;
      const dive = fc.animate([
        { transform: `${T(xA, yA, sA * k0)} rotate(0deg)`, opacity: 1 },
        { transform: `${T(xM, yM, sA * k0 * 0.6)} rotate(${side * 6}deg)`, opacity: 1, offset: 0.45 },
        { transform: `${T(xT, yT, sT)} rotate(0deg)`, opacity: 1, offset: 0.88 },
        { transform: `${T(xT + (B * sT) * 0.08, yT + (bh * sT) * 0.08, sT * 0.84)} rotate(0deg)`, opacity: 0 },
      ], { duration: 600, easing: 'cubic-bezier(0.55, 0, 0.3, 1)', fill: 'forwards' });
      trail(fc, sw, dive);
      return dive.finished;
    }).then(() => {
      fc.remove(); flying.delete(key);
      const c = $(`[data-chip="${q(key)}"]`); if (!c) return;
      c.querySelectorAll('.sw i').forEach((i) => { i.classList.remove('is-wait'); i.animate([{ filter: 'brightness(1.6)' }, { filter: 'brightness(1)' }], { duration: 360 }); });
      trayAbsorb();
      anim(c, [{ transform: 'scale(1)' }, { transform: 'scale(1.06)', offset: 0.4 }, { transform: 'scale(1)' }], { duration: 380, easing: EASE_BOUNCE });
    }).catch(() => { fc.remove(); flying.delete(key); renderTray(); });
  }
  // Unpick: the chip's swatch cracks into its three colours, which drop away; neighbours close the gap.
  function unpick(key) {
    if (flying.has(key) || !ui.picks.includes(key)) return;
    const chip = $(`[data-chip="${q(key)}"]`);
    const finish = () => {
      const before = new Map($$('.t-chip').filter((c) => c !== chip).map((c) => [c.dataset.chip, c.getBoundingClientRect().left]));
      ui.picks = ui.picks.filter((x) => x !== key); savePicks(); renderTray(); refreshCard(key);
      if (prep) prep.touched = true;
      if (!ui.picks.length) { hideTray(); return; }
      if (still()) return;
      $$('.t-chip').forEach((c) => {
        const old = before.get(c.dataset.chip); if (old == null) return;
        const dx = old - c.getBoundingClientRect().left;
        if (Math.abs(dx) > 1) c.animate([{ transform: `translateX(${dx}px)` }, { transform: 'none' }], { duration: 460, easing: EASE_BOUNCE });
      });
    };
    if (!chip || still()) { (chip ? chip.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 140, fill: 'forwards' }).finished : Promise.resolve()).then(finish); return; }
    const stripes = [...chip.querySelectorAll('.sw i')];
    const bits = stripes.map((st, i) => {
      const r = st.getBoundingClientRect();
      const el = document.createElement('i'); el.className = 'fly';
      Object.assign(el.style, { width: `${r.width}px`, height: `${r.height}px`, background: st.style.background, borderRadius: '2px', transform: `translate(${r.left}px, ${r.top}px)` });
      rootEl.appendChild(el);
      const dx = (i - 1) * 14 + (Math.random() - 0.5) * 6;
      return el.animate([
        { transform: `translate(${r.left}px, ${r.top}px)`, opacity: 1 },
        { transform: `translate(${r.left + dx * 0.4}px, ${r.top - 10}px) rotate(${(i - 1) * 20}deg)`, opacity: 1, offset: 0.25 },
        { transform: `translate(${r.left + dx}px, ${r.top + 46 + i * 8}px) rotate(${(i - 1) * 70 + 20}deg)`, opacity: 0 },
      ], { duration: 560 + i * 40, delay: i * 30, easing: 'cubic-bezier(0.5, 0, 0.75, 0.4)', fill: 'forwards' }).finished.then(() => el.remove());
    });
    stripes.forEach((st) => { st.style.visibility = 'hidden'; });
    const out = chip.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(0.92)' }], { duration: 220, delay: 60, easing: EASE_IN, fill: 'forwards' });
    out.finished.then(finish).catch(finish);
    Promise.all(bits).catch(ignoreAbort);
  }
  on(rootEl, 'click', (e) => {
    const p = e.target.closest('[data-pick]');
    if (p) { const k = p.dataset.pick; if (ui.picks.includes(k)) unpick(k); else pick(k); return; }
    const u = e.target.closest('[data-unpick]');
    if (u) unpick(u.dataset.unpick);
  });

  /* ---------------- Style detail ---------------- */
  let detailId = null;
  function fillDetail(key) {
    const p = packBy(key); if (!p) return false;
    detailId = key;
    const artBox = $('#sd-art'); artBox.innerHTML = ''; artBox.appendChild(thumbNode(p, { theme: root.dataset.theme }));
    $('#sd-title').textContent = p.name || p.id;
    $('#sd-desc').textContent = p.plain_summary || '';
    const tags = [...(p.tags?.category || []), ...(p.tags?.vibe || []), ...(p.tags?.custom || [])];
    $('#sd-tags').innerHTML = [sourceLabel(p), ...tags].map((t) => `<span class="tag">${esc(t)}</span>`).join('');
    const tok = p.tokens?.light || {};
    const pal = ['--ui-bg', '--ui-surface', '--ui-text', '--ui-accent'].map((k) => safeSwatch(tok[k], '')).filter(Boolean);
    $('#sd-pal').innerHTML = pal.map((c) => `<div><i style="background:${c}"></i>${esc(c)}</div>`).join('');
    $('#sd-pal').closest('.sd-block').hidden = !pal.length;
    $('#sd-type').textContent = p.copy_voice || ''; $('#sd-type-b').hidden = !p.copy_voice;
    const notFor = [...(p.not_for || []), ...(p.anti_slop || [])];
    $('#sd-fit').textContent = notFor.join('；'); $('#sd-fit-b').hidden = !notFor.length;
    $('#sd-why').textContent = p.color_rationale || ''; $('#sd-why-b').hidden = !p.color_rationale;
    syncDetailBtn();
    return true;
  }
  function syncDetailBtn() {
    const sel = ui.picks.includes(detailId); const b = $('#sd-pick');
    b.textContent = sel ? '移出抽卡候选' : '选入抽卡候选'; b.classList.toggle('is-primary', !sel);
  }
  on($('#sd-pick'), 'click', () => {
    const key = detailId; const sel = ui.picks.includes(key);
    closeModal();
    if (sel) unpick(key); else pick(key);
  });

  /* ---------------- Workshop ---------------- */
  const prepKey = () => `maus-studio-prep:${ws()}`;
  let prep = null; let stagePage = null;
  function pagesOf() {
    const seen = new Map();
    allDrafts().forEach((d) => { if (d.page && !seen.has(d.page)) seen.set(d.page, guessKind(d.page)); });
    (prep?.extraPages || []).forEach((n) => { if (!seen.has(n)) seen.set(n, guessKind(n)); });
    return [...seen.entries()].map(([name, kind]) => ({ id: name, name, kind }));
  }
  const pageName = (id) => id;
  function pvHTML(kind) {
    const r = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
    const K = {
      dash: () => `<i class="t"></i>${r(5, (i) => `<i class="bar${i === 3 ? ' a' : ''}" style="left:${10 + i * 17}%;height:${[40, 62, 48, 70, 55][i]}%;animation-delay:${i * 90}ms"></i>`)}`,
      canvas: () => `<i class="pg"></i>${r(3, (i) => `<i class="pin a" style="left:${[30, 58, 44][i]}%;top:${[30, 44, 64][i]}%;animation-delay:${i * 260}ms"></i>`)}`,
      gallery: () => r(6, (i) => `<i class="tl${i === 4 ? ' a' : ''}" style="left:${10 + (i % 3) * 28}%;top:${14 + Math.floor(i / 3) * 38}%;animation-delay:${i * 110}ms"></i>`),
      list: () => r(5, (i) => `<i class="rw${i === 1 ? ' a' : ''}" style="top:${12 + i * 16}%;animation-delay:${i * 100}ms"></i>`),
      settings: () => r(3, (i) => `<i class="lb" style="top:${22 + i * 24}%"></i><i class="tk" style="top:${20 + i * 24}%;animation-delay:${i * 300}ms"></i><i class="kn" style="top:${20 + i * 24}%;animation-delay:${i * 300}ms"></i>`),
      landing: () => '<i class="h1"></i><i class="h2"></i><i class="cta a"></i><i class="art"></i>',
      pricing: () => r(3, (i) => `<i class="cd${i === 1 ? ' a' : ''}" style="left:${10 + i * 28}%"></i>`),
      form: () => r(3, (i) => `<i class="lb" style="top:${10 + i * 28}%"></i><i class="fd" style="top:${18 + i * 28}%"></i><i class="tx" style="top:${22 + i * 28}%;animation-delay:${i * 500}ms"></i>`),
      article: () => `<i class="h1" style="left:12%;top:12%;width:50%;height:9%"></i>${r(5, (i) => `<i class="ln" style="top:${30 + i * 12}%;width:${[76, 70, 74, 52, 66][i]}%;animation-delay:${i * 160}ms"></i>`)}`,
      generic: () => r(4, (i) => `<i class="bk" style="left:${12 + (i % 2) * 40}%;top:${14 + Math.floor(i / 2) * 40}%;width:34%;height:30%;animation-delay:${i * 120}ms"></i>`),
    };
    return `<span class="pv k-${K[kind] ? kind : 'generic'}" aria-hidden="true">${(K[kind] || K.generic)()}</span>`;
  }
  function axisPv(j, pole) {
    const [, , , , , inner, cls] = AXES[j];
    if (cls === 'ax-d') { const n = pole ? 6 : 2; return `<span class="pv ax ${cls}">${Array.from({ length: n }, (_, i) => `<i style="top:${pole ? 14 + i * 12 : 30 + i * 28}%"></i>`).join('')}</span>`; }
    return `<span class="pv ax ${cls}${pole}">${inner}</span>`;
  }
  const thumb = (key) => `<span class="th" aria-hidden="true" data-th="${esc(key)}"></span>`;
  // Fill each style chip's thumbnail with the pack's real cover (or specimen / swatch fallback).
  function fillThumbs(scope) {
    scope.querySelectorAll('.th[data-th]').forEach((el) => {
      const p = packBy(el.dataset.th);
      el.replaceChildren(p ? thumbNode(p, { theme: root.dataset.theme }) : document.createElement('span'));
    });
  }
  function newPrep() {
    const saved = lsGet(prepKey());
    const base = { pages: [], extraPages: [], vp: 'both', count: '3', more: 6, slots: [], maya: 20, axes: AXES.map(() => 0), axesTouched: false, motion: 'mid', motionNote: '', fid: 'gray', img: false, prefs: {}, note: '', touched: false };
    return saved && typeof saved === 'object' ? { ...base, ...saved, touched: false } : base;
  }
  function savePrep() { if (prep) lsSet(prepKey(), { ...prep, touched: undefined }); }
  const drawN = () => (prep.count === 'more' ? Math.max(6, Math.min(12, +prep.more || 6)) : +prep.count);
  function blendSlot(styles) {
    const map = {}; LAYERS.forEach(([k], j) => { map[k] = styles[j % styles.length]; });
    return { mode: 'blend', styles, assign: 'layer', map };
  }
  function defaultSlot(i) {
    const p = ui.picks;
    if (i < p.length && i < 3) return { mode: 'single', styles: [p[i]], assign: 'layer', map: {} };
    if (p.length >= 2) return blendSlot(p.slice(0, 3));
    return { mode: 'single', styles: [p[0]], assign: 'layer', map: {} };
  }
  const feHabits = () => myHabits().filter((h) => h.state === 'active' && h.kind === 'fe');
  function reconcilePrep() {
    const p = ui.picks; const ids = pagesOf().map((x) => x.id);
    prep.pages = prep.pages.filter((id) => ids.includes(id)); if (!prep.pages.length && ids.length) prep.pages = [ids[0]];
    prep.slots = prep.slots.filter((sl) => sl && Array.isArray(sl.styles));
    prep.slots.forEach((sl, i) => {
      sl.styles = sl.styles.filter((id) => p.includes(id));
      if (sl.mode === 'blend' && sl.styles.length < 2) { if (p.length >= 2) Object.assign(sl, blendSlot(p.slice(0, 3))); else sl.mode = 'single'; }
      if (!sl.styles.length) Object.assign(sl, defaultSlot(i));
      if (sl.mode === 'blend' && sl.assign === 'page' && prep.pages.length < 2) sl.assign = 'layer';
      const keys = sl.assign === 'layer' ? LAYERS.map((l) => l[0]) : prep.pages;
      keys.forEach((k, j) => { if (!sl.styles.includes(sl.map[k])) sl.map[k] = sl.styles[j % sl.styles.length]; });
    });
    const n = drawN();
    while (prep.slots.length < n) prep.slots.push(defaultSlot(prep.slots.length));
    prep.slots.length = n;
    if (!Array.isArray(prep.axes) || prep.axes.length !== AXES.length) prep.axes = AXES.map(() => 0);
    feHabits().forEach((h) => { if (!(h.id in prep.prefs)) prep.prefs[h.id] = true; });
  }
  function renderStage(play) {
    const list = pagesOf(); const pg = list.find((p) => p.id === stagePage) || list.find((p) => prep.pages.includes(p.id)) || list[0];
    const st = $('#pg-stage'); if (!pg) { st.innerHTML = ''; st.hidden = true; return; }
    st.hidden = false;
    stagePage = pg.id;
    st.innerHTML = `${pvHTML(pg.kind)}<div class="cap"><b>${esc(pg.name)}</b><span>${PAGE_KINDS[pg.kind] || PAGE_KINDS.generic}类页面</span><button class="chip replay" type="button" data-replay aria-label="重放 ${esc(pg.name)} 的示意">重放</button></div>`;
    if (!play) st.querySelectorAll('.pv i').forEach((i) => { i.style.animationDelay = '-10s'; });
  }
  const VP_NAME = { desktop: '桌面', mobile: '移动端', both: '两端' };
  function renderPages() {
    const list = pagesOf();
    $('#pages').innerHTML = list.map((pg) => `<button class="pg-chip${pg.id === stagePage ? ' is-show' : ''}" type="button" data-page="${esc(pg.id)}" aria-pressed="${prep.pages.includes(pg.id)}"><span class="bx" aria-hidden="true">${CK}</span>${esc(pg.name)}<small>${PAGE_KINDS[pg.kind] || PAGE_KINDS.generic}</small></button>`).join('');
    $('#pages-src').textContent = list.length ? '页面名取自画板上已有的草稿，也可以自己加' : '还没有页面，先加一页';
    $('#pg1-sum').textContent = `${prep.pages.length} 页 · ${VP_NAME[prep.vp]}`;
  }
  function segBtns(items, cur, attr, dis) {
    return items.map(([v, t]) => `<button type="button" ${attr}="${esc(v)}" aria-pressed="${v === cur}"${dis && dis(v) ? ' class="is-dis"' : ''}>${esc(t)}</button>`).join('');
  }
  function renderSlots() {
    const p = ui.picks;
    $('#slots').innerHTML = prep.slots.map((sl, i) => {
      const modeSeg = `<div class="seg slide" role="group" aria-label="第 ${i + 1} 版的组合方式" style="--n:2"><span class="seg-thumb" aria-hidden="true"></span>
        <button type="button" data-sm="single" data-slot="${i}" aria-pressed="${sl.mode === 'single'}">单一风格</button>
        <button type="button" data-sm="blend" data-slot="${i}" aria-pressed="${sl.mode === 'blend'}" data-tip="${p.length < 2 ? '融合|候选栏里至少要有两套风格才能融合' : '融合|几套风格合成一版：先抽出一套共享底座，再决定哪里用哪套'}">融合</button></div>`;
      const stys = p.map((key) => `<button class="sty" type="button" data-ss="${esc(key)}" data-slot="${i}" aria-pressed="${sl.styles.includes(key)}">${thumb(key)}${esc(packName(key))}</button>`).join('');
      let body = `<div class="stys" role="group" aria-label="第 ${i + 1} 版用哪套风格">${stys}</div>`;
      if (sl.mode === 'blend') {
        const keys = sl.assign === 'layer' ? LAYERS : prep.pages.map((id) => [id, pageName(id)]);
        const rows = keys.map(([k, t]) => `<div class="blend-row"><span>${esc(t)}</span><div class="seg" role="group" aria-label="${esc(t)}取自">${sl.styles.map((key) => `<button type="button" data-bm="${esc(k)}" data-slot="${i}" data-v="${esc(key)}" aria-pressed="${sl.map[k] === key}">${esc(packName(key))}</button>`).join('')}</div></div>`).join('');
        body += `<div class="blend">
          <div class="blend-row"><span>怎么分</span><div class="seg" role="group" aria-label="风格分配方式">${segBtns([['layer', '按层面'], ['page', '按页面']], sl.assign, `data-slot="${i}" data-ba`, (v) => v === 'page' && prep.pages.length < 2)}</div></div>
          ${rows}
          <dl class="harm"><dt>先统一</dt><dd>字阶、间距、圆角分级、色彩角色、组件形状、动效曲线</dd><dt>保留差异</dt><dd>${sl.assign === 'layer' ? '只在指定的层面不同，其余跟随共享底座' : '主视觉、插图、强调色、版块气质；换页面不换产品'}</dd></dl>
        </div>`;
      }
      return `<li class="slot"><div class="slot-head"><b>第 ${i + 1} 版</b>${modeSeg}</div>${body}</li>`;
    }).join('');
    fillThumbs($('#slots'));
    const singles = prep.slots.filter((x) => x.mode === 'single').length;
    $('#pg2-sum').textContent = `${prep.slots.length} 版 · 单一风格 ${singles} · 融合 ${prep.slots.length - singles}`;
  }
  function mayaCopy(v) {
    const c = 100 - v;
    if (v <= 10) return '<b>几乎照搬同类惯例</b>，只换皮。最稳，也最容易和别的产品撞脸。';
    if (v <= 25) return '<b>骨架守惯例，一处有意破例</b>：有记忆点，用户不用重新学怎么用。大多数产品停在这里。';
    if (v <= 45) return '<b>版式或交互有明显新意</b>，主操作仍然一眼可见。';
    if (v === 50) return '<b>惯例和新意各一半</b>，容易两头不讨好。建议往任一边挪一挪。';
    return `<span class="flag">倒挂</span><b>新意 ${v}% 超过惯例 ${c}%</b>：你要的是意想不到。这一档按<b>概念稿</b>出，容易脱离现有后端结构和数据形态，适合找灵感，不适合直接开发。画板上会标「概念稿」。`;
  }
  function renderMaya() {
    const v = prep.maya; const el = $('#maya');
    el.value = v; el.style.setProperty('--p', `${v}%`);
    el.closest('.maya').classList.toggle('is-flip', v > 50);
    el.setAttribute('aria-valuetext', `惯例 ${100 - v}，新意 ${v}`);
    $('#maya-val').textContent = `惯例 ${100 - v} · 新意 ${v}`;
    $('#maya-desc').innerHTML = mayaCopy(v);
  }
  const axVal = (j, v) => (v === 0 ? '居中' : `${v < 0 ? AXES[j][3] : AXES[j][4]}${Math.abs(v) === 2 ? '（强）' : ''}`);
  function renderAxes() {
    $('#axes-sum').textContent = prep.axesTouched ? '已手动调整' : '全部居中';
    $('#axes').innerHTML = AXES.map(([, t, en, a, b], j) => `<div class="axis"><span class="nm"><strong>${t}</strong><small>${en}</small></span>
      <span class="ex">${axisPv(j, 0)}${a}</span>
      <span class="rg"><input type="range" min="-2" max="2" step="1" value="${prep.axes[j]}" data-axis="${j}" aria-label="${t}：${a}到${b}" aria-valuetext="${axVal(j, prep.axes[j])}"><span class="vv" id="axv-${j}">${axVal(j, prep.axes[j])}</span></span>
      <span class="ex">${axisPv(j, 1)}${b}</span></div>`).join('')
      + (prep.axesTouched ? '<p class="axes-note"><button type="button" data-axes-reset>全部回到居中</button></p>' : '');
  }
  function avRow(id, t, sub, sel, kind) {
    return `<li class="av${sel ? '' : ' is-off'}"><button class="ck" type="button" role="checkbox" aria-checked="${sel}" data-av="${kind}" data-id="${esc(id)}" aria-label="${esc(t)}">${CK}</button><span class="t">${esc(t)}</span>${sub}</li>`;
  }
  const prefList = () => feHabits().map((h) => ({ id: h.id, t: h.text, src: `前端习惯 · ${scopeLabel(h)}` }));
  function renderAvoid() {
    $('#av-base-n').textContent = `${AV_BASE.length} 项`;
    $('#av-base').innerHTML = AV_BASE.map((t) => `<li class="av"><span class="dot" aria-hidden="true">${CK}</span><span class="t">${t}</span></li>`).join('');
    const prefs = prefList();
    $('#av-prefs').innerHTML = prefs.length ? prefs.map((r) => avRow(r.id, r.t, `<span class="src">${esc(r.src)}</span>`, !!prep.prefs[r.id], 'prefs')).join('')
      : '<li class="av is-off"><span class="t">还没有生效的前端习惯</span></li>';
    const pOn = prefs.filter((r) => prep.prefs[r.id]).length;
    $('#pg6-sum').textContent = `基线 ${AV_BASE.length} · 偏好 ${pOn}/${prefs.length}`;
  }
  function briefText() {
    const L = [];
    L.push('[MAUS Studio 出稿定稿]');
    L.push(`项目：${ws()}`);
    L.push(`页面：${prep.pages.map(pageName).join('、') || '（未选）'} · 视口：${{ desktop: '桌面 1440', mobile: '移动端 390', both: '桌面 1440 + 移动端 390' }[prep.vp]} · 用项目真实文案`);
    const ref = (key) => { const p = packBy(key); return p ? `${p.name}（风格包 ${p.source || 'builtin'}/${p.id}）` : key; };
    L.push('', `## 出 ${drawN()} 版`);
    prep.slots.forEach((sl, i) => {
      if (sl.mode === 'single') L.push(`${i + 1}. 单一风格：${ref(sl.styles[0])}`);
      else {
        const keys = sl.assign === 'layer' ? LAYERS : prep.pages.map((id) => [id, pageName(id)]);
        L.push(`${i + 1}. 融合（按${sl.assign === 'layer' ? '层面' : '页面'}）：${keys.map(([k, t]) => `${t}←${packName(sl.map[k])}`).join('，')}`);
        L.push(`   用到的风格包：${sl.styles.map(ref).join('、')}`);
        L.push('   先调和：从这几套里抽一套共享底座（字阶、间距、圆角分级、色彩角色、组件形状、动效曲线），出稿前先给调和表，不能拼成几个产品');
      }
    });
    L.push('', `## 新鲜度（MAYA）：惯例 ${100 - prep.maya} / 新意 ${prep.maya}${prep.maya > 50 ? ' —— 倒挂，按概念稿出，push_canvas_draft 时 concept 填 true' : ''}`);
    if (prep.axesTouched) L.push(`## 视觉调性：${AXES.map(([, t], j) => `${t}${axVal(j, prep.axes[j])}`).join(' · ')}`);
    L.push(`## 动效：${{ low: '几乎不动，只有淡入淡出', mid: '适度，状态变化和切页有过渡', high: '丰富，入场编排、滚动叙事、拾取反馈' }[prep.motion]}`);
    if (prep.motionNote) L.push(`   细节：${prep.motionNote}`);
    L.push('', '## 避开这些');
    L.push(`质量基线：${AV_BASE.join('；')}`);
    prefList().filter((r) => prep.prefs[r.id]).forEach((r) => L.push(`- ${r.t}`));
    L.push('', `## 出稿：${prep.fid === 'gray' ? '第一轮只出灰度线框，选中后再上色' : '直接出完整视觉'}；${prep.img ? '主视觉位置生成配图' : '不生成配图，用开源素材或留出图位'}`);
    if (prep.note) L.push('', '## 补充说明', prep.note);
    L.push('', '每版用 push_canvas_draft 作为待审草稿推到画板，page 填页面名，slot 填第几版；评审时对照本定稿打分。');
    return L.join('\n');
  }
  let lastBrief = '';
  function renderBrief() {
    renderAvoid();
    const t = briefText(); const box = $('#pb-text');
    if (lastBrief && t !== lastBrief && !still()) {
      const a = lastBrief.split('\n'); const b = t.split('\n');
      box.innerHTML = b.map((ln, i) => (a[i] !== ln ? `<mark>${esc(ln)}</mark>` : esc(ln))).join('\n');
    } else box.textContent = t;
    lastBrief = t;
    const n = drawN();
    $('#pb-cost').innerHTML = n > 5 ? `${n} 版 <span class="w">超过 5 版，边际效益递减</span>` : `${n} 版`;
    $('#dock-cost').textContent = `${n} 版 · ${prep.pages.length} 页`;
    $('#prep-go').textContent = '开始铸造'; $('[data-prep-go]').textContent = '开始铸造';
    $('#pg1-sum').textContent = `${prep.pages.length} 页 · ${VP_NAME[prep.vp]}`;
    $('#prep-go').disabled = !prep.pages.length; $('[data-prep-go]').disabled = !prep.pages.length;
    savePrep();
  }
  function syncPrepSegs() {
    $$('#prep [data-pk]').forEach((g) => { const v = String(prep[g.dataset.pk]); g.querySelectorAll('[data-pv]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.pv === v))); });
    $('#pg-more').hidden = prep.count !== 'more'; $('#prep-more').value = prep.more;
    $('#pg-more-warn').hidden = prep.count !== 'more';
    $('#prep-img').setAttribute('aria-checked', String(prep.img));
    $('#prep-note').value = prep.note; $('#mo-note').value = prep.motionNote;
  }
  function renderPrep() {
    reconcilePrep(); syncPrepSegs(); renderStage(false); renderPages(); renderSlots(); renderMaya(); renderAxes(); renderBrief();
    $('#prep-proj').textContent = `${projName()} · 候选 ${ui.picks.length} 套风格`;
    $('#pb-sub').textContent = '开始铸造时原样发到对话';
    $('#prep-go').dataset.tip = '开始铸造|把最终定稿发到对话，助手按定稿出稿并推到画板';
    $('[data-prep-go]').dataset.tip = $('#prep-go').dataset.tip;
    syncSlides(false);
  }
  function touch(full) { prep.touched = true; $('#tray-go-t').textContent = '回到工坊'; if (full) { reconcilePrep(); renderPages(); renderSlots(); renderAxes(); } renderBrief(); syncSlides(true); }

  const peek = $('#sty-peek'); let peekFor = null;
  function showPeek(btn) {
    const p = packBy(btn.dataset.ss); if (!p) return;
    if (peekFor !== btn) { const a = $('#sp-art'); a.innerHTML = ''; a.appendChild(thumbNode(p, { theme: root.dataset.theme })); peekFor = btn; }
    const r = btn.getBoundingClientRect(); const w = 200, h = peek.offsetHeight || 212;
    let top = r.top - h - 10; if (top < 72) top = r.bottom + 10;
    peek.style.left = `${Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2))}px`; peek.style.top = `${top}px`;
    peek.classList.add('is-on');
  }
  function hidePeek() { peek.classList.remove('is-on'); peekFor = null; }
  const prepEl = $('#prep');
  on(prepEl, 'pointerover', (e) => { const b = e.target.closest('.sty'); if (b && e.pointerType !== 'touch') showPeek(b); else if (!b && peekFor) hidePeek(); });
  on(prepEl, 'pointerleave', hidePeek);
  on(prepEl, 'focusin', (e) => { const b = e.target.closest('.sty'); if (b && b.matches(':focus-visible')) showPeek(b); else if (peekFor) hidePeek(); });
  on(prepEl, 'scroll', hidePeek, { passive: true });

  on(prepEl, 'click', (e) => {
    const pg = e.target.closest('[data-page]');
    if (pg) {
      const id = pg.dataset.page;
      if (prep.pages.includes(id)) { if (prep.pages.length === 1) { toast('至少选一页'); return; } prep.pages = prep.pages.filter((x) => x !== id); } else prep.pages.push(id);
      stagePage = id; renderStage(true); $$('.pg-chip').forEach((c) => c.classList.toggle('is-show', c.dataset.page === id));
      pg.setAttribute('aria-pressed', String(prep.pages.includes(id))); touch(false); reconcilePrep(); renderSlots(); syncSlides(false); renderBrief(); return;
    }
    if (e.target.closest('[data-replay]')) { renderStage(true); return; }
    const opt = e.target.closest('.wk-opt');
    if (opt) opt.querySelectorAll('.pv i').forEach((i) => { i.style.animation = 'none'; void i.offsetWidth; i.style.animation = ''; });
    const pv = e.target.closest('[data-pv]');
    if (pv) { const g = pv.closest('[data-pk]'); prep[g.dataset.pk] = pv.dataset.pv; syncPrepSegs(); touch(g.dataset.pk === 'count'); if (g.dataset.pk === 'count' && pv.dataset.pv === 'more') $('#prep-more').focus(); return; }
    const sm = e.target.closest('[data-sm]');
    if (sm) {
      const sl = prep.slots[+sm.dataset.slot];
      if (sm.dataset.sm === 'blend') { if (ui.picks.length < 2) { toast('先回画廊再选一套风格，才能融合'); return; } if (sl.mode !== 'blend') Object.assign(sl, blendSlot(sl.styles.length >= 2 ? sl.styles : ui.picks.slice(0, 3))); }
      else { sl.mode = 'single'; sl.styles = [sl.styles[0]]; }
      touch(true); return;
    }
    const ss = e.target.closest('[data-ss]');
    if (ss) {
      const sl = prep.slots[+ss.dataset.slot]; const id = ss.dataset.ss;
      if (sl.mode === 'single') sl.styles = [id];
      else if (sl.styles.includes(id)) { if (sl.styles.length <= 2) { toast('融合至少要两套风格'); return; } sl.styles = sl.styles.filter((x) => x !== id); }
      else sl.styles.push(id);
      touch(true); const again = $(`[data-ss="${q(id)}"][data-slot="${ss.dataset.slot}"]`); if (again) again.focus({ preventScroll: true }); return;
    }
    const ba = e.target.closest('[data-ba]');
    if (ba) { if (ba.dataset.ba === 'page' && prep.pages.length < 2) { toast('按页面分，要先在上面选两页以上'); return; } prep.slots[+ba.dataset.slot].assign = ba.dataset.ba; touch(true); return; }
    const bm = e.target.closest('[data-bm]'); if (bm) { prep.slots[+bm.dataset.slot].map[bm.dataset.bm] = bm.dataset.v; touch(true); return; }
    const av = e.target.closest('[data-av]');
    if (av) { const bag = prep[av.dataset.av]; bag[av.dataset.id] = !bag[av.dataset.id]; touch(false); const again = $(`[data-av="${av.dataset.av}"][data-id="${q(av.dataset.id)}"]`); if (again) again.focus(); return; }
    const fold = e.target.closest('[data-fold]');
    if (fold) {
      const box = $(`#${fold.dataset.fold}`); const open = box.hidden;
      fold.setAttribute('aria-expanded', String(open)); box.hidden = !open;
      if (open) anim(box, [{ opacity: 0, transform: 'translateY(-6px)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: EASE_OUT_EXPO });
      return;
    }
    if (e.target.closest('[data-axes-reset]')) { prep.axesTouched = false; prep.axes = AXES.map(() => 0); touch(true); $('[data-fold="axes"]').focus(); }
  });
  on($('#page-add'), 'click', () => { const f = $('#page-new'); f.hidden = !f.hidden; if (!f.hidden) $('#page-name').focus(); });
  on($('#page-new'), 'submit', (e) => {
    e.preventDefault(); const name = $('#page-name').value.trim(); if (!name) return;
    if (pagesOf().some((p) => p.id === name)) { toast(`已经有「${name}」了`); return; }
    prep.extraPages = [...(prep.extraPages || []), name]; prep.pages.push(name); stagePage = name;
    renderStage(true); $('#page-name').value = ''; $('#page-new').hidden = true; touch(true);
  });
  on($('#maya'), 'input', (e) => { prep.maya = +e.target.value; renderMaya(); touch(false); });
  on($('#axes'), 'input', (e) => {
    const r = e.target.closest('[data-axis]'); if (!r) return; const j = +r.dataset.axis;
    prep.axes[j] = +r.value; r.setAttribute('aria-valuetext', axVal(j, prep.axes[j])); $(`#axv-${j}`).textContent = axVal(j, prep.axes[j]);
    if (!prep.axesTouched) { prep.axesTouched = true; renderAxes(); $(`[data-axis="${j}"]`).focus(); }
    touch(false);
  });
  on($('#prep-more'), 'change', (e) => { prep.more = Math.max(6, Math.min(12, Math.round(+e.target.value) || 6)); e.target.value = prep.more; touch(true); });
  on($('#prep-img'), 'click', () => { prep.img = !prep.img; syncPrepSegs(); touch(false); });
  on($('#prep-note'), 'input', (e) => { prep.note = e.target.value.trim(); touch(false); });
  on($('#mo-note'), 'input', (e) => { prep.motionNote = e.target.value.trim(); touch(false); });
  on($('#prep-copy'), 'click', async () => {
    try { await navigator.clipboard.writeText(briefText()); toast('定稿已复制'); } catch { openCopy('复制定稿', briefText()); }
  });
  async function startDraw() { if (await sendToChat(briefText(), `${drawN()} 版的最终定稿`)) closePrep('canvas'); }
  on($('#prep-go'), 'click', startDraw);
  on($('[data-prep-go]'), 'click', startDraw);
  on($('#prep-back'), 'click', () => closePrep('styles'));
  on(document, 'keydown', (e) => { if (e.key === 'Escape' && root.dataset.prep === 'on' && !openModalEl && !tipFor && !e.target.closest('textarea, input')) closePrep('styles'); });

  let prepRun = []; let prepSeq = 0;
  const appUnits = () => {
    const narrow = mqNarrow.matches;
    const view = $('.view.is-active');
    return [$('.top'), narrow ? $('#bottombar') : $('#rail'), ...(view ? viewUnits(view, narrow, 1) : [])].filter(Boolean);
  };
  const prepUnits = () => [...prepEl.querySelectorAll('.pu')].filter((el) => { const r = el.getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0; });
  function openPrep() {
    if (!ui.picks.length) return;
    if (!prep) prep = newPrep();
    hideTip(); hidePeek(); renderPrep();
    const seq = ++prepSeq; prepRun.forEach((a) => a.cancel()); prepRun = [];
    const narrow = mqNarrow.matches;
    const tr = (d) => (narrow ? `translateX(${d}px)` : `translateY(${d}px)`);
    root.dataset.prep = 'in';
    prepEl.hidden = false; prepEl.inert = false; prepEl.scrollTop = 0;
    $('.app').inert = true;
    const done = () => { if (seq !== prepSeq) return; root.dataset.prep = 'on'; prepRun.forEach((a) => a.cancel()); prepRun = []; trayWrap.hidden = true; $('#prep-h').focus({ preventScroll: true }); };
    if (still()) {
      prepRun.push($('.app').animate([{ opacity: 1 }, { opacity: 0 }], { duration: 160, fill: 'forwards' }));
      prepRun.push(prepEl.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 180 }));
      prepRun[0].finished.then(done).catch(ignoreAbort); return;
    }
    const outs = appUnits().map((el, i) => { const k = Math.min(i, 6); return el.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: tr(-(28 + k * 6)) }], { duration: 140 + k * 12, delay: k * 10, easing: EASE_IN_QUINT, fill: 'forwards' }); });
    outs.push(trayWrap.animate([{ transform: 'translate(-50%, 0)', opacity: 1 }, { transform: 'translate(-50%, 130%)', opacity: 0 }], { duration: 220, easing: EASE_IN_QUINT, fill: 'forwards' }));
    outs.push($('.app').animate([{ opacity: 1 }, { opacity: 0 }], { duration: 220, easing: EASE_IN_QUINT, fill: 'forwards' }));
    prepRun.push(...outs);
    prepRun.push($('.prep-bg').animate([{ opacity: 0 }, { opacity: 1 }], { duration: 360, delay: 40, easing: 'ease-out', fill: 'backwards' }));
    prepUnits().forEach((el, i) => { const k = Math.min(i, 8); prepRun.push(el.animate([{ opacity: 0, transform: tr(44 + k * 5) }, { opacity: 1, transform: 'none' }], { duration: 440 + k * 16, delay: 50 + k * 24, easing: EASE_OUT_EXPO, fill: 'backwards' })); });
    Promise.all(prepRun.map((a) => a.finished)).then(done).catch(ignoreAbort);
  }
  function closePrep(to) {
    if (!root.dataset.prep) return;
    const seq = ++prepSeq; prepRun.forEach((a) => a.cancel()); prepRun = [];
    const narrow = mqNarrow.matches;
    const tr = (d) => (narrow ? `translateX(${d}px)` : `translateY(${d}px)`);
    const app = $('.app');
    const units = prepUnits(); hidePeek();
    if (to && to !== ui.view) go(to, true);
    root.dataset.prep = 'out'; app.inert = false;
    if (ui.view === 'styles') { trayWrap.hidden = false; trayWrap.classList.add('is-on'); }
    const done = () => { if (seq !== prepSeq) return; prepRun.forEach((a) => a.cancel()); prepRun = []; delete root.dataset.prep; prepEl.hidden = true; prepEl.inert = true; const f = ui.view === 'styles' ? $('#tray-go') : $(`.nav-btn[data-nav="${ui.view}"]`); if (f) f.focus({ preventScroll: true }); };
    if (still()) {
      prepRun.push(prepEl.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 160, fill: 'forwards' }));
      prepRun.push(app.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 180 }));
      prepRun[0].finished.then(done).catch(ignoreAbort); return;
    }
    units.forEach((el, i) => { const k = Math.min(i, 6); prepRun.push(el.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: tr(28 + k * 6) }], { duration: 140 + k * 12, delay: k * 10, easing: EASE_IN_QUINT, fill: 'forwards' })); });
    prepRun.push(prepEl.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 220, easing: EASE_IN_QUINT, fill: 'forwards' }));
    prepRun.push(app.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, delay: 40, easing: 'ease-out', fill: 'backwards' }));
    appUnits().forEach((el, i) => { const k = Math.min(i, 8); prepRun.push(el.animate([{ opacity: 0, transform: tr(-(40 + k * 4)) }, { opacity: 1, transform: 'none' }], { duration: 420 + k * 14, delay: 50 + k * 24, easing: EASE_OUT_EXPO, fill: 'backwards' })); });
    if (ui.view === 'styles') prepRun.push(trayWrap.animate([{ transform: 'translate(-50%, 130%)' }, { transform: 'translate(-50%, -6px)', offset: 0.7 }, { transform: 'translate(-50%, 0)' }], { duration: 480, delay: 160, easing: EASE_OUT, fill: 'backwards' }));
    Promise.all(prepRun.map((a) => a.finished)).then(done).catch(ignoreAbort);
  }
  on($('#tray-go'), 'click', openPrep);
  on(mqNarrow, 'change', () => { if (prep && root.dataset.prep) syncSlides(false); });

  /* ---------------- Canvas: pins, boxes, in-place editor ---------------- */
  const frame = $('#frame'); const stageEl = $('#stage-sunk'); const pop = $('#ann-pop');
  let openId = null; let popAnim = null; let annSeq = 0;
  let boardFor = ''; let work = []; // the current draft's unsent annotations, in local shape
  const curDraft = () => drafts()[ui.boardIdx];
  const toLocal = (a) => ({ id: a.id, type: a.type, x: a.x_pct, y: a.y_pct, w: a.w_pct, h: a.h_pct, note: a.comment || '' });
  const toServer = (a) => (a.type === 'box'
    ? { id: a.id, type: 'box', x_pct: a.x, y_pct: a.y, w_pct: a.w, h_pct: a.h, comment: a.note }
    : { id: a.id, type: 'pin', x_pct: a.x, y_pct: a.y, comment: a.note });
  let workFor = null; // { id, workspacePath, viewport } of the draft `work` belongs to
  function pullWork() {
    const d = curDraft();
    work = d ? annsOf(d.id).filter((a) => !a.sent).map(toLocal) : [];
    workFor = d ? { id: d.id, workspacePath: ws(), viewport: d.viewport } : null;
  }
  function persistWork() {
    if (!workFor) return Promise.resolve({ ok: false });
    return actions.saveCanvasAnnotations(workFor.id, work.filter((a) => a.note.trim()).map(toServer), workFor);
  }
  const annNo = (a) => work.indexOf(a) + 1;
  function renderMarks() {
    const layer = frame.querySelector('.ann-layer'); if (!layer) return;
    layer.innerHTML = work.map((a, i) => {
      const open = a.id === openId ? ' is-open' : '';
      const box = a.type === 'box' ? `<span class="ann-box${open}" style="left:${a.x}%;top:${a.y}%;width:${a.w}%;height:${a.h}%"></span>` : '';
      const label = a.note || '还没写意见';
      return `${box}<button class="ann-mark${a.type === 'box' ? ' is-box' : ''}${open}" type="button" data-ann="${esc(a.id)}" style="left:${a.x}%;top:${a.y}%" aria-label="批注 ${i + 1}：${esc(label)}" title="${esc(label)}">${i + 1}</button>`;
    }).join('');
  }
  function pendingGroups() {
    return drafts().map((d) => ({ d, list: annsOf(d.id).filter((a) => !a.sent) })).filter((x) => x.list.length);
  }
  function renderBasket() {
    const b = pendingGroups(); const n = b.reduce((a, x) => a + x.list.length, 0);
    $('#basket-sum').textContent = b.length > 1 ? `${n} 条 · ${b.length} 个页面` : `${n} 条`;
    $('#basket-pages').innerHTML = b.length > 1 ? b.map((x) => `<li><span>${esc(x.d.title)}</span><span class="num">${x.list.length}</span></li>`).join('') : '';
    $('#send-notes').disabled = n === 0;
    $('#send-notes').textContent = n ? `全部发到对话（${n}）` : '全部发到对话';
    $('#basket-note').textContent = '';
    if (!notesSeen) $('#jump-text').textContent = n ? `批注 ${n}` : '批注';
  }
  function renderIdx() {
    const d = curDraft();
    $('#note-count').textContent = `${work.length} 条`;
    $('#idx').innerHTML = work.length ? work.map((a, i) => `<li><button type="button" class="${a.type === 'box' ? 'is-box' : ''} ${a.id === openId ? 'is-open' : ''}" data-ann="${esc(a.id)}"><b>${i + 1}</b><span>${esc(a.note || '（还没写）')}<small>${a.type === 'box' ? '框选' : '落针'}</small></span></button></li>`).join('')
      : `<li class="empty-note">${d ? '还没有批注' : '没有待审草稿'}</li>`;
    renderBasket();
  }
  function renderCompareGrid() {
    const grid = $('#compare-grid'); if (!grid) return;
    const list = drafts();
    grid.innerHTML = list.map((d, idx) => {
      const cnt = annsOf(d.id).filter((a) => !a.sent).length;
      return `<article class="cmp-card">
        <div class="cmp-head"><strong>${esc(d.title)}</strong><small class="num">${esc(vpLabel(d.viewport))}${cnt ? ` · ${cnt} 条批注` : ''}</small></div>
        <div class="cmp-thumb" data-cmp-thumb="${esc(d.id)}"></div>
        <div class="todo-acts"><button class="chip is-ghost" type="button" data-cmp-focus="${idx}">切去精标</button><button class="chip" type="button" data-cmp-approve="${esc(d.id)}">通过</button></div>
      </article>`;
    }).join('');
    list.forEach((d) => { const t = grid.querySelector(`[data-cmp-thumb="${CSS.escape(d.id)}"]`); if (t) t.appendChild(previewNode(d)); });
  }
  function renderBoard() {
    const list = drafts();
    ui.boardIdx = Math.min(ui.boardIdx, Math.max(0, list.length - 1));
    if (list.length < 2) ui.boardCompare = false;
    const d = curDraft();
    const sig = d ? `${d.id}|${d.updated_at}` : '';
    const cmpBtn = $('#board-compare');
    if (cmpBtn) { cmpBtn.hidden = list.length < 2; cmpBtn.setAttribute('aria-pressed', String(ui.boardCompare)); cmpBtn.textContent = ui.boardCompare ? '返回单页' : `同框对比 (${list.length})`; }
    const zoomBtn = $('#board-zoom');
    if (zoomBtn) {
      zoomBtn.hidden = !d || ui.boardCompare;
      zoomBtn.setAttribute('aria-pressed', String(ui.boardZoom === 2));
      zoomBtn.textContent = ui.boardZoom === 2 ? '100% 还原' : '200% 放大';
    }
    const isZoomed = Boolean(d && !ui.boardCompare && ui.boardZoom === 2);
    frame.classList.toggle('is-zoom', isZoomed);
    stageEl.classList.toggle('is-zoom', isZoomed);
    const cmpGrid = $('#compare-grid');
    if (cmpGrid) cmpGrid.hidden = !ui.boardCompare || list.length < 2;
    frame.hidden = !d || ui.boardCompare; $('#board-empty').hidden = !!d;
    const pickSel = $('#page-pick');
    pickSel.innerHTML = list.map((x, i) => `<option value="${i}">${esc(x.title)}${x.concept ? '（概念稿）' : ''}</option>`).join('') || '<option>没有待审草稿</option>';
    pickSel.value = String(ui.boardIdx); pickSel.disabled = !d;
    $('#board-vp').textContent = d ? vpLabel(d.viewport) : '';
    if (sig !== boardFor) {
      closePop(false);
      boardFor = sig;
      frame.innerHTML = '';
      if (d) {
        const { w, h } = parseViewport(d.viewport);
        frame.dataset.vp = w <= 600 ? 'mobile' : 'desktop';
        frame.style.aspectRatio = `${w} / ${h}`;
        frame.appendChild(previewNode(d));
        const layer = document.createElement('div'); layer.className = 'ann-layer'; frame.appendChild(layer);
      }
      pullWork();
    } else if (!openId) {
      pullWork();
    }
    if (ui.boardCompare && list.length >= 2) { closePop(false); renderCompareGrid(); }
    renderMarks();
    renderIdx();
  }
  function markPoint(a) {
    const fr = frame.getBoundingClientRect(); const st = stageEl.getBoundingClientRect();
    return { x: fr.left - st.left + stageEl.scrollLeft + fr.width * a.x / 100, y: fr.top - st.top + stageEl.scrollTop + fr.height * a.y / 100 };
  }
  function openPop(id) {
    const a = work.find((x) => x.id === id); if (!a) return;
    if (openId && openId !== id) commitPop();
    openId = id; renderMarks(); renderIdx();
    pop.hidden = false;
    $('#pop-no').textContent = annNo(a);
    $('#pop-meta').textContent = a.type === 'box' ? '框选区域' : '落针';
    $('#pop-pos').textContent = a.type === 'box' ? `${a.x}%,${a.y}% · ${a.w}×${a.h}%` : `${a.x}%, ${a.y}%`;
    $('#pop-ta').value = a.note;
    const pt = markPoint(a);
    const sw = stageEl.scrollWidth; const sh = stageEl.scrollHeight;
    const pw = pop.offsetWidth; const ph = pop.offsetHeight;
    let left = pt.x + 22; if (left + pw > sw - 12) left = pt.x - pw - 22; left = Math.max(12, Math.min(sw - pw - 12, left));
    let top = pt.y - 24; top = Math.max(12, Math.min(sh - ph - 12, top));
    pop.style.left = `${left}px`; pop.style.top = `${top}px`;
    const ox = pt.x - pop.offsetLeft, oy = pt.y - pop.offsetTop;
    pop.style.transformOrigin = `${ox}px ${oy}px`;
    if (popAnim) popAnim.cancel();
    pop.dataset.ox = ox; pop.dataset.oy = oy;
    popAnim = anim(pop, [{ clipPath: `circle(13px at ${ox}px ${oy}px)`, transform: 'scale(0.92)', opacity: 0.6 }, { clipPath: `circle(150% at ${ox}px ${oy}px)`, transform: 'scale(1)', opacity: 1 }], { duration: 420, easing: EASE_OUT });
    $('#pop-ta').focus({ preventScroll: true });
  }
  // Writes the open note back; returns true when anything changed and needs saving.
  function commitPop() {
    const a = work.find((x) => x.id === openId); if (!a) return false;
    const next = $('#pop-ta').value.replace(/\s+/g, ' ').trim().slice(0, 500);
    const changed = next !== a.note;
    a.note = next;
    return changed;
  }
  function closePop(animated = true) {
    if (!openId) { pop.hidden = true; return Promise.resolve(); }
    const changed = commitPop();
    const id = openId; openId = null;
    const a = work.find((x) => x.id === id);
    const dropped = a && !a.note;
    if (dropped) work = work.filter((x) => x.id !== id);
    const saved = (changed || dropped) ? persistWork() : Promise.resolve();
    if (canvasStale) { canvasStale = false; saved.then(() => actions.loadCanvas()); }
    const done = () => { pop.hidden = true; renderMarks(); renderIdx(); syncDraftText(); const m = frame.querySelector(`[data-ann="${q(id)}"]`); if (m && animated) { anim(m, [{ transform: 'scale(1.35)' }, { transform: 'scale(1)' }], { duration: 420, easing: EASE_BOUNCE }); m.focus({ preventScroll: true }); } };
    if (!animated) { if (popAnim) popAnim.cancel(); done(); return saved; }
    if (popAnim) popAnim.cancel();
    const ox = pop.dataset.ox || 0, oy = pop.dataset.oy || 0;
    popAnim = anim(pop, [{ clipPath: `circle(150% at ${ox}px ${oy}px)`, transform: 'scale(1)', opacity: 1 }, { clipPath: `circle(13px at ${ox}px ${oy}px)`, transform: 'scale(0.94)', opacity: 0 }], { duration: 280, easing: EASE_IN, fill: 'forwards' }, [{ opacity: 1 }, { opacity: 0 }]);
    popAnim.finished.then(() => { if (popAnim) popAnim.cancel(); popAnim = null; done(); }).catch(ignoreAbort);
    return saved;
  }
  on($('#pop-ok'), 'click', () => closePop(true));
  on($('#pop-del'), 'click', () => {
    const id = openId; openId = null;
    work = work.filter((a) => a.id !== id);
    persistWork();
    const out = anim(pop, [{ opacity: 1, transform: 'scale(1)' }, { opacity: 0, transform: 'scale(0.96)' }], { duration: 200, easing: EASE_IN, fill: 'forwards' }, [{ opacity: 1 }, { opacity: 0 }]);
    out.finished.then(() => { out.cancel(); pop.hidden = true; renderMarks(); renderIdx(); frame.focus({ preventScroll: true }); }).catch(ignoreAbort);
  });
  on(pop, 'keydown', (e) => {
    if (e.key === 'Escape') { e.stopPropagation(); closePop(true); }
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) closePop(true);
  });
  let drag = null;
  function pct(e) {
    const r = frame.getBoundingClientRect();
    return { x: Math.max(0, Math.min(100, ((e.clientX - r.left) / r.width) * 100)), y: Math.max(0, Math.min(100, ((e.clientY - r.top) / r.height) * 100)) };
  }
  const newAnnId = () => `n${Date.now().toString(36)}${(annSeq++).toString(36)}`;
  function addAnn(a) {
    work.push(a);
    renderMarks(); renderIdx();
    openPop(a.id);
    const m = frame.querySelector(`[data-ann="${q(a.id)}"]`);
    if (m) anim(m, [{ transform: 'translateY(-10px) scale(0.4)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 360, easing: EASE_OUT });
  }
  on(frame, 'pointerdown', (e) => {
    if (e.button !== 0 || !curDraft()) return;
    if (e.target.closest('[data-ann]')) return;
    if (openId) { closePop(true); return; }
    drag = { start: pct(e), el: null };
    frame.setPointerCapture(e.pointerId);
  });
  on(frame, 'pointermove', (e) => {
    if (!drag) return;
    const p = pct(e); const s = drag.start;
    const r = frame.getBoundingClientRect();
    if (!drag.el && Math.hypot((p.x - s.x) * r.width / 100, (p.y - s.y) * r.height / 100) < 7) return;
    if (!drag.el) { drag.el = document.createElement('span'); drag.el.className = 'ann-box is-drawing'; frame.appendChild(drag.el); }
    const x = Math.min(s.x, p.x), y = Math.min(s.y, p.y);
    Object.assign(drag.el.style, { left: `${x}%`, top: `${y}%`, width: `${Math.abs(p.x - s.x)}%`, height: `${Math.abs(p.y - s.y)}%` });
    drag.end = p;
  });
  on(frame, 'pointerup', () => {
    if (!drag) return;
    const g = drag; drag = null;
    const s = g.start; const p = g.end || s;
    if (g.el) {
      g.el.remove();
      const x = Math.round(Math.min(s.x, p.x)); const y = Math.round(Math.min(s.y, p.y));
      const w = Math.min(100 - x, Math.max(3, Math.round(Math.abs(p.x - s.x))));
      const h = Math.min(100 - y, Math.max(3, Math.round(Math.abs(p.y - s.y))));
      addAnn({ id: newAnnId(), type: 'box', x, y, w, h, note: '' });
    } else {
      addAnn({ id: newAnnId(), type: 'pin', x: Math.round(Math.max(2, Math.min(98, s.x))), y: Math.round(Math.max(2, Math.min(98, s.y))), note: '' });
    }
  });
  on(frame, 'click', (e) => { const m = e.target.closest('[data-ann]'); if (m) { const id = m.dataset.ann; if (openId === id) closePop(true); else openPop(id); } });
  on(frame, 'keydown', (e) => {
    if ((e.key === 'Enter' || e.key === ' ') && e.target === frame && curDraft()) {
      e.preventDefault();
      addAnn({ id: newAnnId(), type: 'pin', x: 50, y: 50, note: '' });
    }
  });
  on($('#idx'), 'click', (e) => { const b = e.target.closest('[data-ann]'); if (b) openPop(b.dataset.ann); });
  on($('#page-pick'), 'change', (e) => {
    closePop(false); ui.boardIdx = Number(e.target.value); ui.boardCompare = false;
    renderBoard();
    anim(frame, [{ opacity: 0, transform: 'scale(0.98)' }, { opacity: 1, transform: 'none' }], { duration: 360, easing: EASE_OUT });
  });
  on($('#board-zoom'), 'click', () => { ui.boardZoom = ui.boardZoom === 2 ? 1 : 2; renderBoard(); });
  on($('#board-compare'), 'click', () => { ui.boardCompare = !ui.boardCompare; if (ui.boardCompare) ui.boardZoom = 1; renderBoard(); });
  on(rootEl, 'click', async (e) => {
    const cf = e.target.closest('[data-cmp-focus]');
    if (cf) { ui.boardIdx = Number(cf.dataset.cmpFocus) || 0; ui.boardCompare = false; renderBoard(); return; }
    const ca = e.target.closest('[data-cmp-approve]');
    if (ca) {
      const did = ca.dataset.cmpApprove;
      const res = await actions.setDraftStatus([did], 'ready');
      if (res.ok) toast('已通过，放进待开发');
      renderBoard();
    }
  });
  on($('#send-notes'), 'click', async () => {
    const saving = closePop(false);
    const btn = $('#send-notes'); btn.disabled = true;
    await saving;
    const res = await actions.sendAnnotations();
    if (res.ok) toast(`${res.count} 条批注已发到对话`);
    renderBoard();
  });
  const jump = $('#jump'); const notesEl = $('.notes');
  let notesSeen = false;
  if (typeof IntersectionObserver === 'function') {
    const io = new IntersectionObserver((es) => { notesSeen = es[0].isIntersecting; syncJump(); }, { threshold: 0.25 });
    io.observe(notesEl); cleanups.push(() => io.disconnect());
  }
  function syncJump() {
    const stacked = mqMid.matches; const showJump = ui.view === 'canvas' && stacked && !!curDraft();
    jump.classList.toggle('is-on', showJump);
    jump.classList.toggle('is-up', notesSeen);
    jump.setAttribute('aria-label', notesSeen ? '回到画面' : '跳到批注');
    if (notesSeen) $('#jump-text').textContent = '回到画面'; else renderBasket();
  }
  on(mqMid, 'change', syncJump);
  on(jump, 'click', () => {
    const target = notesSeen ? $('.board-main') : notesEl;
    target.scrollIntoView({ behavior: still() ? 'auto' : 'smooth', block: 'start' });
  });

  /* ---------------- Tools hub ---------------- */
  function toolRow(t, custom) {
    const cat = custom ? (TOOL_CATS[t.category] ? t.category : 'other') : (ROLE_CAT[t.role] || 'other');
    return {
      id: t.id, name: t.name || t.id, short: (t.name || t.id).replace(/\s*(Official\s*)?MCP$/i, ''),
      cat, custom, registry: !!t.registry_file, raw: t,
      connected: custom || (Array.isArray(t.detected_via) && t.detected_via.length > 0),
      price: custom ? (t.pricing || '自己登记') : (PRICING[t.pricing] || ''),
      desc: t.best_for || t.usage_guide || t.description || '',
      mark: initials(t.name || t.id), color: hashColor(t.id), icon: pluginIcon(t),
    };
  }
  // A tool found through a host plugin shows that plugin's own logo when it ships one.
  const ICON_DATA = /^data:image\/(png|jpeg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/=]+$/;
  const ICON_URL = /^https:\/\/[A-Za-z0-9.-]+(:\d+)?\/[^\s"'<>()]*$/;
  function pluginIcon(t) {
    const plugins = Array.isArray(D().host_plugins) ? D().host_plugins : [];
    for (const tag of (Array.isArray(t.detected_via) ? t.detected_via : [])) {
      const m = /^host-plugin:(.+)$/.exec(String(tag)); if (!m) continue;
      const p = plugins.find((x) => x.id === m[1]); if (!p) continue;
      if (typeof p.icon === 'string' && ICON_DATA.test(p.icon)) return p.icon;
      if (typeof p.icon_url === 'string' && ICON_URL.test(p.icon_url)) return p.icon_url;
    }
    return '';
  }
  const icoHTML = (t) => (t.icon
    ? `<span class="app-ico has-img" data-mark="${esc(t.mark)}" style="--fallback:${t.color}"><img class="app-img" src="${esc(t.icon)}" alt="" loading="lazy" decoding="async"></span>`
    : `<span class="app-ico" style="background:${t.color}">${esc(t.mark)}</span>`);
  on(rootEl, 'error', (e) => {
    const img = e.target; if (!(img instanceof HTMLImageElement) || !img.classList.contains('app-img')) return;
    const box = img.parentElement; box.classList.remove('has-img'); box.style.background = box.style.getPropertyValue('--fallback');
    box.textContent = box.dataset.mark || '';
  }, true);
  function allTools() {
    const design = (Array.isArray(D().design_tools) ? D().design_tools : []).map((t) => toolRow(t, false));
    const custom = (D().custom_tools?.tools || []).map((t) => toolRow(t, true));
    return [...custom, ...design];
  }
  const connectedTools = () => allTools().filter((t) => t.connected);
  function tileHTML(t) {
    const sub = t.connected ? (t.custom ? '自己登记' : '已检测到') : t.price;
    return `<button class="tile" type="button" data-app="${esc(t.id)}" aria-label="${esc(t.name)}" aria-haspopup="dialog" aria-controls="m-app">${icoHTML(t)}<strong>${esc(t.short)}</strong><small>${esc(sub)}</small></button>`;
  }
  function renderTools() {
    const conn = connectedTools();
    $('#conn-count').textContent = conn.length;
    $('#dock').innerHTML = conn.map(tileHTML).join('') + '<button class="tile is-add" id="reg-tile" type="button" data-open="tool" aria-haspopup="dialog" aria-controls="m-tool"><span class="app-ico">+</span><strong>登记</strong><small>自用工具</small></button>';
    const rest = allTools().filter((t) => !t.connected);
    const cats = Object.keys(TOOL_CATS).filter((k) => k === 'all' || rest.some((t) => t.cat === k));
    if (!cats.includes(ui.cat)) ui.cat = 'all';
    $('#cat-filter').innerHTML = cats.length > 2 ? cats.map((k) => `<button type="button" data-cat="${k}" aria-pressed="${ui.cat === k}">${TOOL_CATS[k]}</button>`).join('') : '';
    const list = rest.filter((t) => ui.cat === 'all' || t.cat === ui.cat);
    $('#cat-grid').innerHTML = list.map(tileHTML).join('') || '<p class="status">都已接入</p>';
    $('.cat-sec').hidden = !rest.length;
    layoutDock();
  }
  function layoutDock() {
    const sc = $('#dock-scroll'), dock = $('#dock'); if (!sc || !sc.clientWidth) return;
    const TW = 104, G = 8;
    const cap = Math.max(1, Math.floor((sc.clientWidth - 20 + G) / (TW + G)));
    const rowsMax = mqNarrow.matches ? 1 : 2;
    const n0 = connectedTools().length;
    const fitsAdd = n0 + 1 <= cap * rowsMax;
    const reg = $('#reg-tile'); if (reg) reg.hidden = !fitsAdd; $('#reg-head').hidden = fitsAdd;
    const n = n0 + (fitsAdd ? 1 : 0);
    const rows = n <= cap ? 1 : rowsMax;
    dock.style.gridTemplateColumns = `repeat(${Math.max(1, Math.ceil(n / rows))}, ${TW}px)`;
    syncDockFade();
  }
  function syncDockFade() {
    const sc = $('#dock-scroll'); const max = sc.scrollWidth - sc.clientWidth;
    sc.classList.toggle('fade-l', sc.scrollLeft > 2); sc.classList.toggle('fade-r', sc.scrollLeft < max - 2);
  }
  on($('#dock-scroll'), 'scroll', syncDockFade, { passive: true });
  on($('#dock-scroll'), 'wheel', (e) => {
    const sc = e.currentTarget; if (sc.scrollWidth <= sc.clientWidth || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    const max = sc.scrollWidth - sc.clientWidth;
    if ((e.deltaY < 0 && sc.scrollLeft <= 0) || (e.deltaY > 0 && sc.scrollLeft >= max)) return;
    e.preventDefault(); sc.scrollLeft += e.deltaY;
  }, { passive: false });
  if (typeof ResizeObserver === 'function') {
    const ro = new ResizeObserver(() => layoutDock());
    ro.observe($('#dock-scroll')); cleanups.push(() => ro.disconnect());
  }
  let drawerId = null;
  const X_BTN = '<button class="icon-btn x-btn" type="button" aria-label="关闭" data-close><svg class="ic ic-sm" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>';
  function renderDrawer() {
    const t = allTools().find((x) => x.id === drawerId); if (!t) return;
    const r = t.raw;
    const caps = Array.isArray(r.capabilities) ? r.capabilities : [];
    const url = typeof r.official_url === 'string' && /^https:\/\//.test(r.official_url) ? r.official_url : '';
    $('#dr-box').innerHTML = `
      <div class="dr-head">${icoHTML(t)}
        <div style="min-width:0"><h2 id="dr-title">${esc(t.name)}</h2><p class="lead">${esc([TOOL_CATS[t.cat], t.price].filter(Boolean).join(' · '))}</p></div>${X_BTN}</div>
      ${t.desc ? `<div class="dr-sec"><p>${esc(t.desc)}</p></div>` : ''}
      ${caps.length ? `<div class="dr-sec"><small>能接的活</small><ul class="dr-list">${caps.map((c) => `<li>${esc(c)}</li>`).join('')}</ul></div>` : ''}
      ${r.pitfall ? `<div class="dr-sec"><small>注意</small><p>${esc(r.pitfall)}</p></div>` : ''}
      ${!t.connected && r.install_hint ? `<div class="dr-sec"><small>怎么接</small><p>${esc(r.install_hint)}</p></div>` : ''}
      <div class="modal-acts" style="margin-top:auto">
        ${url ? `<button class="chip is-ghost" type="button" data-url="${esc(url)}">官网</button>` : ''}
        ${t.custom && !t.registry ? `<button class="chip is-ghost" type="button" data-unreg="${esc(t.id)}">移除登记</button>` : ''}
        ${t.connected ? `<button class="chip is-primary" type="button" data-use="${esc(t.id)}">现在用</button>` : `<button class="chip is-primary" type="button" data-connect="${esc(t.id)}">让助手接入</button>`}
      </div>`;
  }
  on(rootEl, 'click', async (e) => {
    const a = e.target.closest('[data-app]');
    if (a) { drawerId = a.dataset.app; renderDrawer(); openModal('app', a); return; }
    const c = e.target.closest('[data-cat]');
    if (c) { ui.cat = c.dataset.cat; renderTools(); return; }
    const t = (attr) => { const b = e.target.closest(`[data-${attr}]`); return b ? allTools().find((x) => x.id === b.dataset[attr.replace(/-./g, (m) => m[1].toUpperCase())]) : null; };
    const k = t('connect');
    if (k) { closeModal(true); sendToChat(`${shortcut('-tools')} 请帮我接入 ${k.name}（${k.id}）。需要登录或密钥时，带我在本机完成授权，密钥不要写进仓库，也不要发到对话里。`, '接入请求'); return; }
    const u = t('use');
    if (u) { closeModal(true); sendToChat(`请用 ${u.name} 处理当前任务`, '指令'); return; }
    const un = t('unreg');
    if (un) {
      closeModal(true);
      const rest = (D().custom_tools?.tools || []).filter((x) => x.id !== un.id && !x.registry_file);
      const res = await actions.saveCustomTools(rest);
      if (res.ok) toast(`已移除「${un.name}」的登记`);
      return;
    }
    const link = e.target.closest('[data-url]');
    if (link) actions.openExternalUrl(link.dataset.url);
  });
  on($('#rescan'), 'click', async () => {
    const before = connectedTools().length;
    await actions.syncStudioState({ silent: true });
    const n = connectedTools().length - before;
    toast(n > 0 ? `新检测到 ${n} 个工具` : '没有发现新工具');
  });
  const reg = { via: 'mcp', jobs: [], auth: false };
  const VIA = { mcp: 'MCP 连接器', cli: '命令行程序', skill: 'Skill', api: '网页 API', unknown: '不确定，请你查一下' };
  function regPrompt() {
    const f = new FormData($('#tool-form'));
    const v = (k) => String(f.get(k) || '').trim();
    const lines = [`[MAUS 接入工具] 请用 ${shortcut('-tools')} 帮我接入一个工具：`, `- 显示名称：${v('name') || '（未填）'}`, `- 调用名：${v('id') || '（未填）'}`, `- 调用方式：${VIA[reg.via]}`];
    if (v('src')) lines.push(`- 官网或仓库：${v('src')}`);
    if ($('#tool-form .reg-more').open || v('price') || reg.jobs.length) {
      lines.push(`- 类别：${$('#tool-form [name=cat]').selectedOptions[0].text}`);
      if (v('price')) lines.push(`- 收费：${v('price')}`);
      if (reg.jobs.length) lines.push(`- 能接的活：${reg.jobs.join('、')}`);
      if (v('cmd')) lines.push(`- 快捷指令：${v('cmd')}`);
      if (v('note')) lines.push(`- 补充：${v('note')}`);
    }
    if (reg.auth) lines.push('- 需要登录或密钥：请带我在本机完成授权，密钥不要写进仓库，也不要发到对话里');
    if (v('json')) lines.push('', '我已写好配置，请先校验再写入：', '```json', v('json'), '```');
    lines.push('', '接好后请登记进 MAUS Studio 工具台。');
    return lines.join('\n');
  }
  function renderRegJobs() {
    const box = $('#reg-jobs'); const inp = $('#reg-job-in');
    box.querySelectorAll('.tag').forEach((t) => t.remove());
    reg.jobs.forEach((j, i) => inp.insertAdjacentHTML('beforebegin', `<span class="tag"><span>${esc(j)}</span><button type="button" data-job-x="${i}" aria-label="删除 ${esc(j)}">${ICON.x}</button></span>`));
    syncRegPrompt();
  }
  function syncRegPrompt() { $('#reg-prompt').textContent = regPrompt(); }
  on($('#reg-job-in'), 'keydown', (e) => {
    if (e.isComposing) return;
    const val = e.currentTarget.value.trim();
    if ((e.key === 'Enter' || e.key === ',' || e.key === '，') && val) { e.preventDefault(); if (!reg.jobs.includes(val) && reg.jobs.length < 8) reg.jobs.push(val); e.currentTarget.value = ''; renderRegJobs(); }
    else if (e.key === 'Enter') e.preventDefault();
    else if (e.key === 'Backspace' && !val && reg.jobs.length) { reg.jobs.pop(); renderRegJobs(); }
  });
  on($('#reg-jobs'), 'click', (e) => { const x = e.target.closest('[data-job-x]'); if (x) { reg.jobs.splice(+x.dataset.jobX, 1); renderRegJobs(); $('#reg-job-in').focus(); } else if (e.target === e.currentTarget) $('#reg-job-in').focus(); });
  on($('#reg-auth'), 'click', (e) => { reg.auth = !reg.auth; e.currentTarget.setAttribute('aria-checked', String(reg.auth)); syncRegPrompt(); });
  on($('#reg-via'), 'click', (e) => { const b = e.target.closest('[data-via]'); if (!b) return; reg.via = b.dataset.via; $$('#reg-via [data-via]').forEach((x) => x.setAttribute('aria-pressed', String(x === b))); syncSlides(true); syncRegPrompt(); });
  on($('#tool-form'), 'input', syncRegPrompt);
  on($('#tool-form'), 'change', syncRegPrompt);
  function regCheck() {
    const f = $('#tool-form'); const st = $('#tl-status');
    const name = f.elements.name, id = f.elements.id;
    let msg = '';
    const idv = id.value.trim();
    if (!name.value.trim()) msg = '填一下显示名称';
    else if (!idv) msg = '填一下调用名';
    else if (!/^[a-z0-9-]+$/.test(idv)) msg = '调用名只能用小写字母、数字和 -';
    else if (allTools().some((t) => t.id === idv)) msg = `调用名 ${idv} 已被占用`;
    else if (f.elements.json.value.trim()) { try { JSON.parse(f.elements.json.value); } catch { msg = '配置 JSON 格式不对'; } }
    st.textContent = msg; st.classList.toggle('is-err', !!msg);
    if (msg) (msg.includes('名称') ? name : msg.includes('JSON') ? f.elements.json : id).focus();
    return !msg;
  }
  on($('#reg-copy'), 'click', async () => {
    if (!regCheck()) return;
    try { await navigator.clipboard.writeText(regPrompt()); toast('已复制'); } catch { openCopy('复制接入请求', regPrompt()); }
  });
  on($('#tool-form'), 'submit', async (e) => {
    e.preventDefault();
    if (!regCheck()) return;
    const sent = await sendToChat(regPrompt(), '接入请求');
    if (!sent) return;
    e.currentTarget.reset(); reg.jobs = []; reg.auth = false; reg.via = 'mcp';
    $('#reg-auth').setAttribute('aria-checked', 'false'); $$('#reg-via [data-via]').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.via === 'mcp')));
    renderRegJobs(); $('#tl-status').textContent = '';
    closeModal();
  });

  /* ---------------- Settings: checks ---------------- */
  let sealedDraft = null;
  let sealedDraftWs = '';
  const MODULE_NAME_MAP = Object.fromEntries(MODULES.map((m) => [m.id, m.name]));
  const curTier = () => { const p = project().display_tier || project().preset; return ({ strict: 'heavy', standard: 'medium' })[p] || p || 'light'; };
  const syncSealedDraftScope = () => {
    const pr = project();
    if (!pr.loaded || !pr.sealed || pr.workspace_path !== sealedDraftWs) {
      sealedDraft = null;
      sealedDraftWs = pr.workspace_path || '';
    }
  };
  const selection = () => {
    syncSealedDraftScope();
    if (project().sealed && sealedDraft) return sealedDraft;
    return project().requested_tier || project();
  };
  const modKey = (m) => (selection().modules || []).find((k) => k === m.id || k.startsWith(`${m.id}:`));
  function renderChecks() {
    const pr = project();
    syncSealedDraftScope();
    const dirty = !!(pr.sealed && sealedDraft && isDraftDirty(pr, sealedDraft));
    if (pr.sealed && sealedDraft && !dirty) sealedDraft = null;
    const activeSel = pr.sealed && dirty ? sealedDraft : (pr.requested_tier || pr);
    const tier = (pr.sealed && dirty ? sealedDraft.tier : pr.requested_tier?.tier) || curTier();
    $$('#tier-seg [data-tier]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.tier === tier)));
    const req = pr.loaded && !pr.sealed && pr.requested_tier;
    $('#tier-pend').hidden = !req;
    if (req) {
      $('#tier-pend-t').textContent = `待应用：${TIER_NAME[req.tier]}`;
      $('#tier-pend-s').textContent = `（现在是${TIER_NAME[curTier()]}）。已写进项目的 .maus/requested-tier.json，助手下次接手这个项目时会按它装好或拆掉对应的门禁。`;
    }
    const showSealDraft = !!(pr.loaded && pr.sealed && dirty);
    $('#seal-draft').hidden = !showSealDraft;
    if (showSealDraft) {
      $('#seal-draft-t').textContent = pr.seal_missing
        ? '门禁历史曾封存且封条缺失，修改需要通过验证'
        : '门禁已封存，修改需要通过验证';
      $('#seal-draft-s').textContent = pr.seal_missing
        ? '当前工作区封条缺失，以下提示词已包含补全封存与验证要求；确认后点击发送，取消则还原。'
        : '以下提示词会根据你当前选择的档位与模块实时生成；确认无误再发送，取消则还原当前设置。';
      $('#seal-prompt').value = buildSealedChangePrompt({
        workspacePath: ws(),
        shortcutPrefix: D().shortcut_prefix || 'maus',
        currentTier: curTier(),
        baseModules: pr.modules || [],
        baseManual: pr.manual || [],
        draft: sealedDraft,
        sealMissing: !!pr.seal_missing,
        moduleNames: MODULE_NAME_MAP,
        tierNames: TIER_NAME,
      });
    } else {
      $('#seal-prompt').value = '';
    }
    syncSlides(ui.view === 'settings');
    const sec = $('#s-check').closest('section');
    if (!pr.loaded) { $('#tier-desc').textContent = '先在顶部选一个项目'; $('#check-fold').hidden = true; $('#tier-seg').hidden = true; return; }
    $('#check-fold').hidden = false; $('#tier-seg').hidden = false;
    const mods = activeSel.modules || [];
    const editable = pr.sealed || (!pr.profile_exists || pr.editable !== false);
    const hasAutoGate = mods.includes('gate') && !(activeSel.manual || []).includes('gate');
    const customNoGate = tier === 'custom' && !hasAutoGate;
    $('#tier-desc').textContent = pr.seal_missing
      ? `${TIER_NAME[tier] || pr.package_label} · 门禁历史曾封存且封条缺失，修改需通过验证${dirty ? '（预览中 · 未发送）' : ''}`
      : pr.sealed
        ? `${TIER_NAME[tier] || pr.package_label} · 门禁已封存，修改需通过验证${dirty ? '（预览中 · 未发送）' : ''}`
        : `${TIER_NAME[tier] || pr.package_label} · ${mods.length} 项开启${customNoGate ? ' · 未开自动工程门禁' : ''}`;
    const row = (m) => {
      const key = modKey(m);
      const isOn = !!key;
      const lvl = key && key.includes(':') ? key.split(':')[1] : (m.levels ? m.levels[0] : null);
      const canEdit = editable;
      const levels = m.levels && isOn && canEdit
        ? `<span class="seg" role="group" aria-label="${m.name}强度">${m.levels.map((l, i) => `<button type="button" data-level="${m.id}:${l}" aria-pressed="${l === lvl}">${m.levelNames[i]}</button>`).join('')}</span>`
        : (m.levels && isOn ? `<span class="mod-st">${m.levelNames[m.levels.indexOf(lvl)] || ''}</span>` : '');
      const manual = activeSel.manual?.includes(m.id);
      const trigger = isOn && canEdit ? `<span class="seg" role="group" aria-label="${m.name}触发方式">
        <button type="button" data-mode="auto" data-id="${m.id}" aria-pressed="${!manual}">自动</button>
        <button type="button" data-mode="manual" data-id="${m.id}" aria-pressed="${!!manual}">仅手动</button></span>` : '';
      const run = manual && isOn && !req && !dirty ? `<button class="chip" type="button" data-run="${m.id}">运行</button>` : '';
      const ctl = canEdit
        ? `<button class="switch" type="button" role="switch" aria-checked="${isOn}" data-mod-toggle="${m.id}" aria-label="${m.name}"></button>`
        : `<span class="mod-st${isOn ? ' is-on' : ''}">${isOn ? '开启' : '未开'}</span>`;
      return `<div class="mod-row"><div><strong>${m.name}</strong><p>${m.note}</p></div><div class="ctl">${levels}${trigger}${run}${ctl}</div></div>`;
    };
    $('#check-list').innerHTML = `<div class="grp-title">核心</div>${MODULES.filter((m) => m.group === 'core').map(row).join('')}
      <div class="grp-title">附加</div>${MODULES.filter((m) => m.group === 'addon').map(row).join('')}`;
    sec.dataset.sealed = String(!!pr.sealed);
  }
  function tierAsk(tier) {
    const sealNote = project().seal_missing
      ? '该项目 Git 历史曾密封但当前工作区封条缺失（删文件不会解封，验收会报篡改），请先确认重新封存（maus-gate reseal）后再调整。'
      : (project().sealed ? '项目已密封，请保留密封保护。' : '请按项目里的 requested-tier.json 应用全部模块及触发方式。');
    return `${shortcut('-onboarding')} 请把项目「${ws()}」的自动检查档位从「${TIER_NAME[curTier()]}」改成「${TIER_NAME[tier]}」（preset=${tier}）。${sealNote}先告诉我会改哪些文件，等我确认再改，改完删掉这个记录。`;
  }
  on($('#tier-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-tier]'); if (!b) return;
    const pr = project();
    const want = b.dataset.tier;
    if (pr.sealed) {
      syncSealedDraftScope();
      const base = sealedDraft || createBaseDraft(pr);
      const next = applyDraftTier(base, want);
      sealedDraft = isDraftDirty(pr, next) ? next : null;
      if (want === 'custom') $('#check-fold').open = true;
      renderChecks();
      return;
    }
    if (want === 'custom') {
      $('#check-fold').open = true;
      $$('#tier-seg [data-tier]').forEach((el) => el.setAttribute('aria-pressed', String(el === b)));
      syncSlides(true);
      return;
    }
    const res = await actions.requestProjectTier(want);
    renderChecks();
    if (res.ok) toast(project().requested_tier ? '已保存，待应用' : '已自动保存检查设置');
  });
  on($('#tier-undo'), 'click', () => actions.requestProjectTier(curTier(), true));
  on($('#tier-apply'), 'click', () => { const t = project().requested_tier?.tier; if (t) sendToChat(tierAsk(t), '改档位请求'); });
  on($('#seal-cancel'), 'click', () => {
    sealedDraft = null;
    renderChecks();
    toast('已取消草稿修改');
  });
  on($('#seal-send'), 'click', async () => {
    const prompt = ($('#seal-prompt').value || '').trim();
    if (!prompt) return;
    await sendToChat(prompt, '修改密封订阅');
  });
  const city = createCity({ $, on, actions, project, projName, hideTip, toast });
  let returnToReport = null;
  function showCity(trigger) {
    returnToReport = openModalEl === MODALS.report ? { trigger: lastTrigger, index: rpIdx, track: ui.track } : null;
    hideTip();
    setCityTab('code');
    openModal('city', trigger);
    city.open();
  }
  on(rootEl, 'click', (e) => {
    const trigger = e.target.closest('[data-city-open]');
    if (trigger) showCity(trigger);
  });
  on($('#check-list'), 'click', async (e) => {
    const run = e.target.closest('[data-run]');
    if (run) {
      if (run.dataset.run === 'structure') { showCity(run); await city.run(); return; }
      const m = MODULES.find((x) => x.id === run.dataset.run);
      const command = ['ui', 'gate', 'security', 'prompt'].includes(m.id) ? `请使用 maus-gate verify --include-manual ${m.id}。` : '';
      return sendToChat(`请只为项目「${ws()}」运行一次「${m.name}」(${modKey(m)}) 及其必要前置检查，按 MAUS 对应流程报告结果，保留仅手动设置。${command}`, '手动检查');
    }
    const mode = e.target.closest('[data-mode]');
    const tg = e.target.closest('[data-mod-toggle]');
    const lv = e.target.closest('[data-level]');
    const pr = project();
    if (pr.sealed && (mode || tg || lv)) {
      syncSealedDraftScope();
      const base = sealedDraft || createBaseDraft(pr);
      let next = null;
      if (mode) {
        next = applyDraftModuleChange(base, modKey({ id: mode.dataset.id }), true, mode.dataset.mode);
      } else if (tg) {
        const m = MODULES.find((x) => x.id === tg.dataset.modToggle);
        const key = modKey(m);
        next = key
          ? applyDraftModuleChange(base, key, false)
          : applyDraftModuleChange(base, m.levels ? `${m.id}:${m.levels[0]}` : m.id, true);
      } else if (lv) {
        next = applyDraftModuleChange(base, lv.dataset.level, true);
      }
      if (next) {
        sealedDraft = isDraftDirty(pr, next) ? { tier: next.tier, modules: next.modules, manual: next.manual } : null;
        renderChecks();
        if (next.notes?.length) toast(next.notes.join('，'));
      }
      return;
    }
    let res = null;
    if (mode) {
      res = await actions.toggleProjectModule(modKey({ id: mode.dataset.id }), true, mode.dataset.mode);
    } else if (tg) {
      const m = MODULES.find((x) => x.id === tg.dataset.modToggle);
      const key = modKey(m);
      res = key
        ? await actions.toggleProjectModule(key, false)
        : await actions.toggleProjectModule(m.levels ? `${m.id}:${m.levels[0]}` : m.id, true);
    } else if (lv) {
      res = await actions.toggleProjectModule(lv.dataset.level, true);
    }
    if (res) renderChecks();
    if (res?.ok) toast(res.result?.notes?.join('，') || (project().requested_tier ? '已保存，待应用' : '已自动保存检查设置'));
  });

  function renderRoutePill() {
    const pill = $('#route-pill');
    if (!pill) return;
    const rt = D().delivery_route || {};
    const prefH = D().prefs?.preferred_harness || rt.preferred_harness || 'auto';
    const readyChs = (S.targetChannels || []).filter((c) => c.drain_ready);
    const chSel = $('#channel-select');
    const selectedCh = readyChs.find((c) => c.id === S.selectedChannelId) || readyChs[0] || null;
    if (chSel) {
      const showPicker = readyChs.length >= 1 && (!rt.direct_ready || readyChs.length > 1);
      chSel.hidden = !showPicker;
      if (showPicker) {
        chSel.innerHTML = readyChs.map((c) => {
          const hName = HARNESS_LABEL[c.host] || c.host;
          const wsName = baseName(c.workspace) || c.id;
          return `<option value="${esc(c.id)}">${esc(hName)} · ${esc(wsName)}</option>`;
        }).join('');
        chSel.value = selectedCh ? selectedCh.id : '';
      }
    }
    const crossReady = Boolean(selectedCh && readyChs.length > 0);
    const direct = Boolean(rt.direct_ready || crossReady || S.hostCapabilities?.message);
    const hostLabel = HARNESS_LABEL[rt.launch_host] || rt.launch_host || '';
    const chHostLabel = selectedCh ? (HARNESS_LABEL[selectedCh.host] || selectedCh.host) : '';
    const targetLabel = HARNESS_LABEL[prefH] || prefH;
    const active = Array.isArray(rt.active_harnesses) ? rt.active_harnesses : [];
    pill.hidden = false;
    pill.classList.toggle('is-direct', direct);
    pill.classList.toggle('is-copy', !direct);
    const label = rt.direct_ready
      ? `直连${hostLabel ? ` · ${hostLabel}` : ''}`
      : crossReady
        ? `可投递 · ${chHostLabel}`
        : `独立 · ${prefH !== 'auto' ? `目标 ${targetLabel}` : (active.length ? `在线 ${active.join('/')}` : '复制发送')}`;
    pill.innerHTML = `<span class="sq" aria-hidden="true"></span><span>${esc(label)}</span>`;
    const tipTitle = direct ? '已连接可投递对话' : '未直连对话（将复制发送）';
    const tipBody = active.length ? `当前项目在线工具：${active.join('、')}` : '点此前往设置页调整默认目标工具';
    pill.dataset.tip = `${tipTitle}|${tipBody}`;
    const det = $('#route-detail');
    if (det) {
      det.textContent = active.length
        ? `当前项目在线：${active.join('、')} · ${direct ? '支持直连或跨端投递' : '当前页面以复制发给目标助手'}`
        : (direct ? '当前可向目标对话投递消息' : '独立打开面板时标明复制或发送给哪个助手');
    }
  }
  on($('#route-pill'), 'click', () => go('settings'));
  on($('#channel-select'), 'change', (e) => {
    if (e.target.value && typeof actions.selectTargetChannel === 'function') actions.selectTargetChannel(e.target.value);
  });

  /* ---------------- Settings: learning, prefs ---------------- */
  function renderLearn() {
    const mode = D().spokesperson?.learning_mode || 'unset';
    $$('#learn-seg [data-learn]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.learn === mode)));
    const p = D().prefs || {};
    $$('#report-seg [data-report]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.report === (p.report || 'plain'))));
    $$('#ask-seg [data-ask]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.ask === (p.ask || 'brief'))));
    $$('#ambition-seg [data-ambition]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.ambition === (p.ambition || 'base'))));
    $$('#harness-seg [data-harness]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.harness === (p.preferred_harness || 'auto'))));
    $$('#branch-seg [data-branch]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.branch === (p.branch_policy || 'major'))));
    const ac = $('#set-autocommit');
    if (ac) ac.setAttribute('aria-checked', String(p.auto_commit_non_main === true));
    const dd = $('#set-devdebug');
    if (dd) dd.setAttribute('aria-checked', String(p.dev_debug === true));
    const dbgOpen = D().debug_log?.open_count || 0;
    const dsum = $('#debug-sum');
    if (dsum) dsum.textContent = `${dbgOpen} 条`;
    const dbadge = $('#dev-fold-badge');
    if (dbadge) dbadge.textContent = p.dev_debug === true ? (dbgOpen ? `已开启 · ${dbgOpen} 条` : '已开启') : (dbgOpen ? `${dbgOpen} 条待看` : '');
    renderTaskRouting();
    const rf = reframe();
    $('#set-reframe').setAttribute('aria-checked', String(rf.on));
    $('#rf-cfg').hidden = !rf.on;
    $$('#rf-when [data-rf-when]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.rfWhen === rf.when)));
    $$('#rf-depth [data-rf-depth]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.rfDepth === rf.depth)));
    $$('#rf-show [data-rf-show]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.rfShow === rf.show)));
    renderRoutePill();
    syncSlides(false);
  }
  function reframe() {
    const r = D().prefs?.reframe || {};
    return { on: r.on === true, when: r.when || 'repeat', depth: r.depth || 'why', show: r.show || 'tail' };
  }
  const saveReframe = async (patch) => {
    const res = await actions.savePrefs({ reframe: { ...reframe(), ...patch } });
    if (res && res.ok) toast('已自动保存：意图转译');
  };
  on($('#set-reframe'), 'click', () => saveReframe({ on: !reframe().on }));
  [['rf-when', 'when', 'rfWhen'], ['rf-depth', 'depth', 'rfDepth'], ['rf-show', 'show', 'rfShow']].forEach(([id, key, ds]) => {
    on($(`#${id}`), 'click', (e) => {
      const b = e.target.closest('button'); if (!b || b.dataset[ds] === reframe()[key]) return;
      saveReframe({ [key]: b.dataset[ds] });
    });
  });
  on($('#learn-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-learn]'); if (!b) return;
    if (b.dataset.learn === D().spokesperson?.learning_mode) return;
    const res = await actions.saveSpokespersonConfig({ preference_learning: b.dataset.learn });
    if (res && res.ok) toast('已自动保存：学习方式');
  });
  on($('#report-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-report]'); if (!b) return;
    const res = await actions.savePrefs({ report: b.dataset.report });
    if (res && res.ok) toast('已自动保存：汇报口吻');
  });
  on($('#ask-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-ask]'); if (!b) return;
    const res = await actions.savePrefs({ ask: b.dataset.ask });
    if (res && res.ok) toast('已自动保存：开工前提问');
  });
  on($('#ambition-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-ambition]'); if (!b) return;
    const res = await actions.savePrefs({ ambition: b.dataset.ambition });
    if (res && res.ok) toast('已自动保存：能力上限');
  });
  on($('#harness-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-harness]'); if (!b) return;
    const res = await actions.savePrefs({ preferred_harness: b.dataset.harness });
    if (res && res.ok) toast('已自动保存：默认目标工具');
  });
  on($('#branch-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-branch]'); if (!b) return;
    const res = await actions.savePrefs({ branch_policy: b.dataset.branch });
    if (res && res.ok) toast('已自动保存：新分支倾向');
  });
  on($('#set-autocommit'), 'click', async () => {
    const cur = D().prefs?.auto_commit_non_main === true;
    const res = await actions.savePrefs({ auto_commit_non_main: !cur });
    if (res && res.ok) toast(!cur ? '已开启：main 以外自动提交' : '已关闭：main 以外自动提交');
  });
  let dbgIssueCache = {};
  const FALLBACK_SLOT_META = [
    { id: 'arch', label: '总体方案与架构', hint: '系统边界、选型与长期规划' },
    { id: 'backend', label: '后端与核心工程', hint: '服务端逻辑、数据结构与重构' },
    { id: 'frontend', label: '前端界面与交互', hint: '视觉审美、排版布局与微调' },
    { id: 'tests_grunt', label: '杂活与测试脚本', hint: '样板代码、批量脚本与重复排查' },
    { id: 'review', label: '独立只读审稿', hint: '建议与编码选用不同模型家族' },
  ];
  const TIER_CHOICES = [['official-direct', '官方直连'], ['vetted-third-party', '三方托管'], ['unreviewed', '本地 / 开源']];
  function renderTaskRouting() {
    const tr = D().task_routing || {};
    const cfg = tr.config || { enabled: false, slots: {} };
    const meta = (Array.isArray(tr.slots_meta) && tr.slots_meta.length) ? tr.slots_meta : FALLBACK_SLOT_META;
    const detected = Array.isArray(tr.detected) ? tr.detected : [];
    const onBtn = $('#set-routing-on');
    if (onBtn) onBtn.setAttribute('aria-checked', String(cfg.enabled === true));
    const badge = $('#routing-fold-badge');
    if (badge) {
      const assigned = meta.filter((m) => {
        const s = cfg.slots?.[m.id];
        return s && ((s.harness && s.harness !== 'main_harness') || s.model);
      }).length;
      badge.textContent = cfg.enabled === true ? (assigned ? `已启用 · ${assigned} 项分工` : '已启用') : '未开启';
    }
    const detBox = $('#routing-detected');
    if (detBox) {
      const ready = detected.filter((x) => x.installed || x.online);
      detBox.innerHTML = ready.length
        ? ready.map((x) => `<span class="rt-chip" title="${esc(x.version || x.binary || '')}">${esc(x.name)}</span>`).join('')
        : '<span class="set-val">暂未检测到外部 CLI（将全部使用当前主工具）</span>';
    }
    const grid = $('#routing-slots');
    if (grid) {
      const choices = [{ id: 'main_harness', name: '当前主工具' }, ...detected.map((x) => ({
        id: x.id,
        name: `${x.name}${x.installed || x.online ? '' : '（未检测到）'}`,
      }))];
      grid.innerHTML = meta.map((m) => {
        const cur = cfg.slots?.[m.id] || { harness: 'main_harness', model: '', trust_tier: 'official-direct', fallback: 'main_harness' };
        const hOpts = choices.map((c) => `<option value="${esc(c.id)}"${c.id === (cur.harness || 'main_harness') ? ' selected' : ''}>${esc(c.name)}</option>`).join('');
        const curH = cur.harness || 'main_harness';
        const extraOpt = choices.some((c) => c.id === curH) ? '' : `<option value="${esc(curH)}" selected>${esc(curH)}</option>`;
        const tOpts = TIER_CHOICES.map(([v, lbl]) => `<option value="${v}"${v === (cur.trust_tier || 'official-direct') ? ' selected' : ''}>${lbl}</option>`).join('');
        return `<div class="rt-row" data-slot="${esc(m.id)}">
          <div class="rt-meta"><strong>${esc(m.label)}</strong><small>${esc(m.hint || '')}</small></div>
          <select class="rt-in" data-rt-field="harness" aria-label="${esc(m.label)} 工具">${hOpts}${extraOpt}</select>
          <input class="rt-in" type="text" data-rt-field="model" value="${esc(cur.model || '')}" placeholder="模型别名（可选）" maxlength="80" aria-label="${esc(m.label)} 模型" />
          <select class="rt-in" data-rt-field="trust_tier" aria-label="${esc(m.label)} 信任等级">${tOpts}</select>
        </div>`;
      }).join('');
    }
  }
  async function commitRoutingDraft(nextCfg) {
    const res = await actions.saveTaskRouting(nextCfg);
    if (res && res.ok) toast('已自动保存：任务分工路由');
  }
  on($('#set-routing-on'), 'click', async () => {
    const cfg = D().task_routing?.config || { enabled: false, slots: {} };
    await commitRoutingDraft({ enabled: !(cfg.enabled === true), slots: cfg.slots || {} });
  });
  on($('#routing-probe-btn'), 'click', async () => {
    const res = await actions.probeHarnesses(false);
    if (res && res.ok) toast('已刷新本机工具探测');
  });
  on($('#routing-draft-btn'), 'click', async () => {
    const res = await actions.probeHarnesses(true);
    if (res && res.ok && res.suggested) {
      await commitRoutingDraft({ enabled: true, slots: res.suggested.slots || {} });
    }
  });
  on($('#routing-slots'), 'change', async (e) => {
    const row = e.target.closest('[data-slot]');
    const field = e.target.dataset?.rtField;
    if (!row || !field) return;
    const cfg = D().task_routing?.config || { enabled: false, slots: {} };
    const nextSlots = JSON.parse(JSON.stringify(cfg.slots || {}));
    const sid = row.dataset.slot;
    const cur = nextSlots[sid] || { harness: 'main_harness', model: '', trust_tier: 'official-direct', fallback: 'main_harness' };
    cur[field] = e.target.value.trim();
    if (field === 'harness') {
      const hit = (D().task_routing?.detected || []).find((x) => x.id === cur.harness);
      if (hit?.default_trust_tier) cur.trust_tier = hit.default_trust_tier;
    }
    nextSlots[sid] = cur;
    await commitRoutingDraft({ enabled: cfg.enabled === true, slots: nextSlots });
  });
  function renderDebugModal() {
    const box = $('#dbg-box'); if (!box) return;
    const dbg = D().debug_log || {};
    const rows = [...(dbg.entries || [])].reverse();
    const listHtml = rows.length
      ? rows.map((item) => {
        const iss = dbgIssueCache[item.id];
        const previewHtml = iss
          ? (iss.error
            ? `<p class="status is-err">${esc(iss.error)}</p>`
            : `<div class="dbg-preview"><pre class="rp-pre">${esc(`${iss.title}\n\n${iss.body}`)}</pre><div class="todo-acts"><button class="chip is-ghost" type="button" data-dbg-copy="${esc(item.id)}">复制脱敏正文</button><button class="chip is-primary" type="button" data-dbg-open="${esc(item.id)}">去 GitHub 提 Issue</button></div></div>`)
          : '';
        return `<li class="dbg-item">
          <div class="dbg-top"><span class="sev">${esc(item.category || 'other')}</span><strong>${esc(item.tool_or_hook || 'maus')}</strong><small class="mono">${esc((item.created_at || '').slice(0, 16).replace('T', ' '))}</small></div>
          <p class="dbg-sum">${esc(item.summary || '')}</p>
          ${item.evidence ? `<pre class="rp-pre">${esc(item.evidence)}</pre>` : ''}
          <div class="todo-acts"><button class="chip is-primary" type="button" data-dbg-issue="${esc(item.id)}">脱敏预览 / 提 Issue</button><button class="chip is-ghost" type="button" data-dbg-del="${esc(item.id)}">忽略</button></div>
          ${previewHtml}
        </li>`;
      }).join('')
      : '<li class="status">暂无本地诊断记录。在设置开启「开发者诊断」后，仅遇到 MAUS 真实异常时才会记入这里。</li>';
    box.innerHTML = `
      <div class="plane-head" style="align-items:flex-start;flex-wrap:nowrap">
        <div><h2 id="dbg-title">开发者诊断日志（本地）</h2><p class="lead">上传前由确定性脚本自动剥离本机路径、项目名与密钥字样，你可以先看脱敏全文再决定是否提交。</p></div>
        <button class="icon-btn x-btn" type="button" aria-label="关闭" data-close><svg class="ic ic-sm" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>
      </div>
      <ul class="dbg-list">${listHtml}</ul>
      <div class="modal-acts">${rows.length ? '<button class="chip is-ghost" type="button" id="dbg-clear-all">全部清空</button>' : ''}</div>`;
  }
  on($('#set-devdebug'), 'click', async () => {
    const cur = D().prefs?.dev_debug === true;
    const res = await actions.savePrefs({ dev_debug: !cur });
    if (res && res.ok) toast(!cur ? '已开启：开发者诊断（Dev Debug）' : '已关闭：开发者诊断');
  });
  on($('#open-debug-btn'), 'click', (e) => { renderDebugModal(); openModal('debug', e.currentTarget); });
  on(rootEl, 'click', async (e) => {
    const issBtn = e.target.closest('[data-dbg-issue]');
    if (issBtn) {
      const id = issBtn.dataset.dbgIssue;
      issBtn.disabled = true; issBtn.textContent = '脱敏生成中…';
      const res = await actions.buildDebugIssue(id);
      dbgIssueCache[id] = res?.ok ? res : { error: res?.error || '生成失败' };
      renderDebugModal();
      return;
    }
    const copyBtn = e.target.closest('[data-dbg-copy]');
    if (copyBtn) {
      const iss = dbgIssueCache[copyBtn.dataset.dbgCopy]; if (!iss) return;
      const full = `${iss.title}\n\n${iss.body}`;
      try { await navigator.clipboard.writeText(full); toast('脱敏 Issue 正文已复制'); } catch { openCopy('复制脱敏正文', full); }
      return;
    }
    const openBtn = e.target.closest('[data-dbg-open]');
    if (openBtn) {
      const iss = dbgIssueCache[openBtn.dataset.dbgOpen];
      if (iss?.url) await actions.openExternalUrl(iss.url);
      return;
    }
    const delBtn = e.target.closest('[data-dbg-del]');
    if (delBtn) {
      delete dbgIssueCache[delBtn.dataset.dbgDel];
      await actions.clearDebugEvents(delBtn.dataset.dbgDel);
      renderDebugModal();
      return;
    }
    if (e.target.closest('#dbg-clear-all')) {
      dbgIssueCache = {};
      await actions.clearDebugEvents('');
      renderDebugModal();
    }
  });

  /* ---------------- Habits ---------------- */
  function myHabits() {
    const g = (D().habits?.habits || []).filter((h) => h.enabled !== false)
      .map((h) => ({ id: h.id, kind: habitKind(h.trigger), scope: 'global', text: h.rule, from: h.updated_at ? fmtDay(h.updated_at) : '', state: 'active', raw: h }));
    const p = (D().project_habits?.habits || [])
      .map((h) => ({ id: h.id, kind: habitKind(h.trigger), scope: 'project', text: h.rule, from: h.updated_at ? fmtDay(h.updated_at) : '', state: 'active', raw: h }));
    const w = candidates().map((c) => ({ id: c.id, kind: habitKind(c.trigger), scope: ui.scopePick[c.id] || (c.scope === 'project' ? 'project' : 'global'), text: c.rule, from: (c.evidence || [])[0] || '', state: 'wait', hits: c.seen_count || 0, raw: c }));
    return [...g, ...p, ...w];
  }
  const scopeLabel = (h) => (h.scope === 'global' ? '全局' : '本项目');
  function habRow(h, inline) {
    const scopePart = h.state === 'wait'
      ? `采纳为 <button class="scope-pick" type="button" data-scope-pick="${esc(h.id)}" aria-label="采纳范围：${scopeLabel(h)}，点击切换">${scopeLabel(h)}</button>`
      : scopeLabel(h);
    const hits = h.state === 'wait' && D().spokesperson?.learning_mode === 'silent_promote' && h.hits ? ` · 已出现 ${h.hits}/3 次` : '';
    const acts = h.state === 'wait'
      ? `<button class="chip is-primary" type="button" data-hab-yes="${esc(h.id)}">采纳</button><button class="chip is-ghost" type="button" data-hab-no="${esc(h.id)}">忽略</button>`
      : `${h.scope === 'project' ? `<button class="chip is-ghost" type="button" data-hab-promote="${esc(h.id)}" data-tip="升为全局|去掉项目细节后写进全局习惯，所有项目都生效">升为全局</button>` : ''}<button class="chip is-ghost" type="button" data-hab-off="${esc(h.id)}" data-scope="${h.scope}">${h.scope === 'project' ? '移除' : '停用'}</button>`;
    const from = h.from ? ` · ${esc(h.from)}` : '';
    if (inline) return `<li class="hab" data-hab="${esc(h.id)}"><span class="hab-t" title="${esc(h.text)}"><span class="kind">${KIND[h.kind]}</span><span class="tx">${esc(h.text)}</span></span><small>${scopePart}</small><span class="acts" style="flex:none">${acts}</span></li>`;
    return `<li class="hab" data-hab="${esc(h.id)}"><strong class="hab-t"><span class="kind">${KIND[h.kind]}</span><span class="tx">${esc(h.text)}</span></strong><small>${scopePart}${from}${hits}</small><span class="acts">${acts}</span></li>`;
  }
  function renderHabits() {
    const mine = myHabits();
    const act = mine.filter((h) => h.state === 'active'); const wait = mine.filter((h) => h.state === 'wait');
    const g = act.filter((h) => h.scope === 'global').length;
    $('#hab-sum').textContent = `全局 ${g} · 本项目 ${act.length - g} · 待选 ${wait.length}`;
    const SHOW = 2;
    $('#hab-inline').innerHTML = wait.slice(0, SHOW).map((h) => habRow(h, true)).join('')
      + (wait.length > SHOW ? `<li class="more"><button type="button" data-open="habits" data-htab-open="wait" aria-haspopup="dialog" aria-controls="m-habits">还有 ${wait.length - SHOW} 条待选</button></li>` : '');
    $('#hb-lead').textContent = `${projName()} · ${LEARN[D().spokesperson?.learning_mode || 'unset']}`;
    $('#htab-active').textContent = `已生效 ${act.length}`; $('#htab-wait').textContent = `待选区 ${wait.length}`;
    $$('[data-htab]').forEach((b) => { const sel = b.dataset.htab === ui.habTab; b.setAttribute('aria-selected', String(sel)); b.tabIndex = sel ? 0 : -1; });
    $$('#hab-filter [data-hk]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.hk === ui.habKind)));
    $$('#hab-scope [data-hs]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.hs === ui.habScope)));
    const list = (ui.habTab === 'active' ? act : wait).filter((h) => (ui.habKind === 'all' || h.kind === ui.habKind) && (ui.habScope === 'all' || h.scope === ui.habScope));
    $('#hab-list').innerHTML = list.length ? list.map((h) => habRow(h, false)).join('')
      : `<li class="hab"><small>${ui.habKind !== 'all' || ui.habScope !== 'all' ? '这个筛选下没有习惯' : ui.habTab === 'active' ? '还没有生效的习惯' : '待选区是空的'}</small></li>`;
  }
  on(rootEl, 'click', async (e) => {
    const t = e.target.closest('[data-htab]'); if (t) { ui.habTab = t.dataset.htab; renderHabits(); return; }
    const hk = e.target.closest('[data-hk]'); if (hk) { ui.habKind = hk.dataset.hk; renderHabits(); return; }
    const hs = e.target.closest('[data-hs]'); if (hs) { ui.habScope = hs.dataset.hs; renderHabits(); return; }
    const sp = e.target.closest('[data-scope-pick]');
    if (sp) {
      const h = myHabits().find((x) => x.id === sp.dataset.scopePick && x.state === 'wait');
      if (h) { ui.scopePick[h.id] = h.scope === 'global' ? 'project' : 'global'; renderHabits(); const again = $(`[data-scope-pick="${q(h.id)}"]`); if (again) again.focus(); }
      return;
    }
    const pr = e.target.closest('[data-hab-promote]');
    if (pr) {
      const h = myHabits().find((x) => x.id === pr.dataset.habPromote && x.scope === 'project');
      if (!h) return;
      hideTip();
      // Promoting moves the habit: it is removed from the project so it does not apply twice.
      actions.startPromoteProjectHabit(h.raw, { removeFromProject: true });
      const rule = S.uiDrafts?.promoteDraft?.rule || h.text;
      const res = await actions.confirmPromoteProjectHabit();
      if (res && res.ok) toast(`已升为全局：「${rule}」`);
      return;
    }
    const off = e.target.closest('[data-hab-off]');
    if (off) {
      const id = off.dataset.habOff;
      if (off.dataset.scope === 'project') await actions.saveProjectHabits((D().project_habits?.habits || []).filter((x) => x.id !== id));
      else await actions.saveHabits((D().habits?.habits || []).map((x) => (x.id === id ? { ...x, enabled: false } : x)));
      return;
    }
    const y = e.target.closest('[data-hab-yes]'); const n = e.target.closest('[data-hab-no]');
    if (!y && !n) return;
    const id = (y || n).dataset[y ? 'habYes' : 'habNo'];
    const h0 = myHabits().find((x) => x.id === id && x.state === 'wait');
    const li = (y || n).closest('.hab');
    await anim(li, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateX(14px)' }], { duration: 200, easing: EASE_IN, fill: 'forwards' }, [{ opacity: 1 }, { opacity: 0 }]).finished.catch(ignoreAbort);
    const res = await actions.resolveHabitCandidate(y ? 'accept' : 'dismiss', id, y && h0 ? { scope: h0.scope } : {});
    if (!res.ok) li.getAnimations().forEach((a) => a.cancel());
  });

  /* ---------------- Sliding segments + tips ---------------- */
  function syncSlides(animate) {
    $$('.seg.slide').forEach((seg) => {
      const btns = [...seg.querySelectorAll('button')];
      const idx = btns.findIndex((b) => b.getAttribute('aria-pressed') === 'true');
      const th = seg.querySelector('.seg-thumb'); if (!th) return;
      th.hidden = idx < 0;
      th.classList.toggle('is-anim', !!animate && !still());
      th.style.setProperty('--i', Math.max(0, idx));
    });
  }
  const tipEl = $('#tip'); let tipFor = null; let tipTimer = 0;
  function showTip(el, x) {
    const [t, d = ''] = el.dataset.filename ? [el.dataset.filename, el.dataset.tip] : el.dataset.tip.split('|');
    if (tipFor !== el) { tipEl.innerHTML = `<strong>${esc(t)}</strong>${esc(d)}`; tipFor = el; }
    const w = tipEl.offsetWidth, h = tipEl.offsetHeight;
    const r = el.getBoundingClientRect();
    const left = Math.max(8, Math.min(innerWidth - w - 8, x - w / 2));
    let top = r.top - h - 10; if (top < 8) top = Math.min(innerHeight - h - 8, r.bottom + 10);
    tipEl.style.transform = `translate(${left}px, ${top}px)`;
    tipEl.classList.add('is-on');
  }
  function hideTip() { tipEl.classList.remove('is-on'); tipFor = null; }
  on(document, 'pointermove', (e) => {
    if (e.pointerType !== 'mouse') return;
    const el = e.target.closest && e.target.closest('[data-tip]');
    if (el && rootEl.contains(el)) showTip(el, e.clientX); else if (tipFor) hideTip();
  });
  on(document, 'pointerdown', (e) => {
    if (e.pointerType === 'mouse') return;
    const el = e.target.closest && e.target.closest('[data-tip]'); if (!el) return;
    const r = el.getBoundingClientRect(); showTip(el, r.left + r.width / 2);
    clearTimeout(tipTimer); tipTimer = setTimeout(hideTip, 2200);
  });
  on(document, 'focusin', (e) => { const el = e.target.closest && e.target.closest('[data-tip]'); if (el && el.matches(':focus-visible')) { const r = el.getBoundingClientRect(); showTip(el, r.left + r.width / 2); } });
  on(document, 'focusout', hideTip);
  on(window, 'scroll', () => { if (tipFor) hideTip(); }, { passive: true });

  /* ---------------- Modal system ---------------- */
  const MODALS = { city: $('#m-city'), backup: $('#m-backup'), style: $('#m-style'), habits: $('#m-habits'), tool: $('#m-tool'), ready: $('#m-ready'), app: $('#m-app'), report: $('#m-report'), quality: $('#m-quality'), debug: $('#m-debug'), copy: $('#m-copy') };
  let openModalEl = null; let lastTrigger = null;
  function openModal(name, trigger) {
    if (openModalEl) closeModal(true);
    const m = MODALS[name]; if (!m) return;
    lastTrigger = trigger || document.activeElement; openModalEl = m;
    m.inert = false; root.style.overflow = 'hidden';
    void m.querySelector('.modal-box').offsetWidth;
    m.classList.add('is-open');
    const f = m.querySelector('[role="tab"][aria-selected="true"], .modal-box input:not([type=file]), .modal-box [data-close]');
    (f || m.querySelector('.modal-box')).focus({ preventScroll: true });
  }
  function closeModal(silent) {
    if (!openModalEl) return;
    const m = openModalEl; openModalEl = null;
    m.classList.remove('is-open');
    root.style.overflow = '';
    if (m === MODALS.city) {
      city.close();
      if (!silent && returnToReport) {
        const { trigger, index, track } = returnToReport;
        returnToReport = null;
        ui.track = track;
        openReport(index, trigger);
        return;
      }
    }
    if (m === MODALS.copy && S.copyFallbackModal) actions.closeCopyFallbackModal();
    if (!silent && lastTrigger && document.contains(lastTrigger)) lastTrigger.focus({ preventScroll: true });
  }
  Object.values(MODALS).forEach((m) => {
    const box = m.querySelector('.modal-box');
    box.tabIndex = -1;
    on(box, 'transitionend', (e) => { if (e.target === box && e.propertyName === 'opacity' && openModalEl !== m) m.inert = true; });
  });
  on(rootEl, 'click', (e) => {
    const o = e.target.closest('[data-open]');
    if (o) {
      const name = o.dataset.open;
      if (name === 'backup') setBkTab(o.dataset.tab || 'export');
      if (name === 'habits') { ui.habTab = o.dataset.htabOpen || 'active'; renderHabits(); }
      if (name === 'ready') { boxTab = o.dataset.boxTab || (readyDrafts().length ? 'ready' : 'archived'); renderReady(); }
      if (name === 'tool') syncRegPrompt();
      openModal(name, o); return;
    }
    const d = e.target.closest('[data-detail]');
    if (d) { if (fillDetail(d.dataset.detail)) openModal('style', d); return; }
    if (e.target.closest('[data-close]')) closeModal();
  });
  on(document, 'keydown', (e) => {
    if (e.key === 'Escape' && tipFor) { hideTip(); return; }
    if (!openModalEl) { if (e.key === 'Escape' && openId) closePop(true); return; }
    const box = openModalEl.querySelector('.modal-box');
    if (e.key === 'Escape') { e.preventDefault(); closeModal(); return; }
    if (e.key === 'Tab') {
      const f = $$('button:not([disabled]), input, textarea, select, [tabindex="0"]', box).filter((n) => n.getClientRects().length && !n.closest('[hidden]'));
      if (!f.length) return;
      if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    }
    if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && e.target.matches('[data-bktab]')) setBkTab(e.target.dataset.bktab === 'export' ? 'import' : 'export', true);
  });
  // Manual-copy dialog: used when neither the host nor the clipboard accepted the text.
  function openCopy(label, text, reason) {
    $('#cp-title').textContent = label || '手动发送';
    $('#cp-lead').textContent = reason || '自动发送没成功，全选下面的内容，复制后粘贴到对话里';
    $('#cp-text').value = text;
    openModal('copy');
    requestAnimationFrame(() => $('#cp-text').select());
  }

  /* ---------------- Backup (portable profile) ---------------- */
  const todayStr = () => new Date().toISOString().slice(0, 10);
  let exportJson = '';
  function setStatus(msg, err) { const s = $('#bk-status'); s.textContent = msg; s.classList.toggle('is-err', !!err); }
  function setBkTab(tab, focus) {
    $$('[data-bktab]').forEach((b) => { const sel = b.dataset.bktab === tab; b.setAttribute('aria-selected', String(sel)); b.tabIndex = sel ? 0 : -1; if (sel && focus) b.focus(); });
    $('#panel-export').hidden = tab !== 'export'; $('#panel-import').hidden = tab !== 'import';
    setStatus('');
  }
  on(rootEl, 'click', (e) => { const b = e.target.closest('[data-bktab]'); if (b) setBkTab(b.dataset.bktab); });
  function download(name, text) {
    const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
    const a = document.createElement('a'); a.href = url; a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  let savedPath = '';
  const revealLabel = () => (/mac/i.test(navigator.platform || navigator.userAgent) ? '在访达中显示' : '在文件夹中显示');
  on($('#do-export'), 'click', async () => {
    const btn = $('#do-export'); btn.disabled = true;
    setStatus('正在保存…');
    const res = await actions.exportMausProfile({ save: true });
    btn.disabled = false;
    if (!res.ok) { setStatus(res.error || '保存失败', true); return; }
    exportJson = res.bundle_json; savedPath = res.saved_path || '';
    const s = res.summary || {};
    const fileName = savedPath ? baseName(savedPath) : `maus-profile-${todayStr()}.json`;
    $('#pkg-name').textContent = fileName;
    $('#pkg-size').textContent = `约 ${(new Blob([exportJson]).size / 1024).toFixed(1)} KB`;
    $('#pkg-list').innerHTML = [`习惯 ${s.habits || 0} 条`, `个人风格包 ${s.packs || 0} 套`, `登记的工具 ${s.custom_tools || 0} 个`].map((t) => `<li>${t}</li>`).join('');
    $('#pkg').hidden = false; $('#do-copy').hidden = false;
    $('#pkg-where').hidden = !savedPath; $('#pkg-path').textContent = savedPath;
    const canReveal = !!savedPath && actions.canRevealProfileBackup && actions.canRevealProfileBackup();
    $('#do-reveal').hidden = !canReveal; $('#do-reveal').textContent = revealLabel();
    $('#dl-label').textContent = '再存一份';
    if (savedPath) { setStatus(`已保存到「下载」文件夹：${fileName}`); return; }
    // No host file access (opened as a plain web page): fall back to a browser download.
    try { download(fileName, exportJson); setStatus(`已交给浏览器下载：${fileName}，在浏览器的下载列表里能找到`); }
    catch { openCopy('复制备份内容', exportJson, '这个面板不允许直接下载，全选下面的内容另存为 .json'); }
  });
  on($('#do-reveal'), 'click', async () => { if (savedPath) await actions.revealProfileBackup(savedPath); });
  on($('#do-copy'), 'click', async () => {
    try { await navigator.clipboard.writeText(exportJson); setStatus('已复制，可以粘到另一台电脑的「导入恢复」里'); }
    catch { openCopy('复制备份内容', exportJson, '剪贴板不可用，全选下面的内容手动复制'); }
  });
  let importReady = '';
  async function readFile(f) {
    if (!f) return;
    try { $('#imp-text').value = await f.text(); setStatus(`已读取 ${f.name}`); preview(); }
    catch { setStatus('这个文件读不出来，确认是 MAUS 导出的 .json', true); }
  }
  on($('#imp-file'), 'change', (e) => readFile(e.target.files?.[0]));
  const drop = $('#drop');
  ['dragenter', 'dragover'].forEach((t) => on(drop, t, (e) => { e.preventDefault(); drop.classList.add('is-over'); }));
  ['dragleave', 'drop'].forEach((t) => on(drop, t, (e) => { e.preventDefault(); drop.classList.remove('is-over'); }));
  on(drop, 'drop', (e) => readFile(e.dataTransfer.files?.[0]));
  on($('#imp-text'), 'input', () => { importReady = ''; $('#do-merge').disabled = true; $('#imp-preview').hidden = true; });
  async function preview() {
    const raw = $('#imp-text').value.trim();
    const pv = $('#imp-preview'); importReady = ''; $('#do-merge').disabled = true; pv.hidden = true;
    if (!raw) { setStatus('先选一个备份文件，或粘贴配置文本', true); return; }
    try { JSON.parse(raw); } catch { setStatus('这段文本不是有效的 JSON，检查一下是否复制完整', true); return; }
    setStatus('正在比对…');
    const res = await actions.importMausProfile(raw, 'merge', true);
    if (!res.ok) { setStatus(res.error || '这不是 MAUS 的配置备份', true); return; }
    const s = res.summary || {};
    const items = [
      [`习惯：新增 ${s.habits_added || 0} 条，更新 ${s.habits_updated || 0} 条`, !(s.habits_added || s.habits_updated)],
      [`待选习惯：新增 ${s.candidates_added || 0} 条`, !s.candidates_added],
      [`风格包：新增 ${s.packs_added || 0} 套，更新 ${s.packs_updated || 0} 套`, !(s.packs_added || s.packs_updated)],
      [`工具：新增 ${s.tools_added || 0} 个`, !s.tools_added],
      [`设计库：新增 ${s.libraries_added || 0} 个`, !s.libraries_added],
      [s.prefs_updated ? '偏好设置：会更新' : '偏好设置：不变', !s.prefs_updated],
    ];
    pv.innerHTML = items.map(([t, skip]) => `<li class="${skip ? 'is-skip' : ''}">${esc(t)}</li>`).join('');
    pv.hidden = false;
    anim(pv, [{ opacity: 0, transform: 'translateY(-4px)' }, { opacity: 1, transform: 'none' }], { duration: 320, easing: EASE_OUT });
    const any = items.some(([, skip]) => !skip);
    importReady = any ? raw : '';
    $('#do-merge').disabled = !any;
    setStatus(any ? '确认无误后点「确认合并」' : '和本机一致，没有要合并的内容');
  }
  on($('#do-parse'), 'click', preview);
  on($('#do-merge'), 'click', async () => {
    if (!importReady) return;
    $('#do-merge').disabled = true;
    const res = await actions.importMausProfile(importReady, 'merge', false);
    if (!res.ok) { setStatus(res.error || '合并失败', true); $('#do-merge').disabled = false; return; }
    importReady = ''; setStatus('已合并到本机配置');
  });

  /* ---------------- Search ---------------- */
  const sIn = $('#search-in'); const sPop = $('#search-pop');
  let sHits = []; let sIdx = -1;
  const norm = (s) => String(s || '').toLowerCase();
  function searchIndex() {
    const out = [];
    (D().saved_projects || []).forEach((p) => out.push({ type: '项目', label: p.name || baseName(p.workspace_path), sub: p.workspace_path, hay: [p.name, p.workspace_path, p.package_label], go: () => { go('home'); if (p.workspace_path !== ws()) actions.selectProject(p.workspace_path); } }));
    packs().forEach((p) => out.push({ type: '风格', label: p.name || p.id, sub: p.plain_summary || '', hay: [p.name, p.id, p.plain_summary, ...(p.tags?.category || []), ...(p.tags?.vibe || []), ...(p.tags?.custom || [])], go: () => { go('styles'); if (fillDetail(packKeyOf(p))) openModal('style', sIn); } }));
    myHabits().forEach((h) => out.push({ type: '习惯', label: h.text, sub: `${KIND[h.kind]} · ${h.state === 'wait' ? '待选' : scopeLabel(h)}`, hay: [h.text], go: () => { ui.habTab = h.state === 'wait' ? 'wait' : 'active'; ui.habKind = 'all'; ui.habScope = 'all'; renderHabits(); openModal('habits', sIn); } }));
    return out;
  }
  function renderSearch() {
    const qv = norm(sIn.value.trim());
    if (!qv) { closeSearch(); return; }
    const words = qv.split(/\s+/);
    sHits = searchIndex().filter((it) => { const hay = norm(it.hay.join(' ')); return words.every((w) => hay.includes(w)); }).slice(0, 8);
    sIdx = sHits.length ? 0 : -1;
    sPop.innerHTML = sHits.length
      ? sHits.map((it, i) => `<button type="button" role="option" id="sr-${i}" class="sr" data-sr="${i}" aria-selected="${i === sIdx}"><span class="sr-type">${it.type}</span><span class="sr-main"><strong>${esc(it.label)}</strong>${it.sub ? `<small>${esc(it.sub)}</small>` : ''}</span></button>`).join('')
      : '<p class="sr-empty">没找到。可以搜项目名、风格名、标签或习惯里的字</p>';
    sPop.hidden = false; sIn.setAttribute('aria-expanded', 'true');
    syncSearchSel();
  }
  function syncSearchSel() {
    $$('[data-sr]', sPop).forEach((b, i) => b.setAttribute('aria-selected', String(i === sIdx)));
    if (sIdx >= 0) { sIn.setAttribute('aria-activedescendant', `sr-${sIdx}`); $(`#sr-${sIdx}`, sPop).scrollIntoView({ block: 'nearest' }); } else sIn.removeAttribute('aria-activedescendant');
  }
  function closeSearch() { sPop.hidden = true; sIn.setAttribute('aria-expanded', 'false'); sIn.removeAttribute('aria-activedescendant'); sHits = []; sIdx = -1; }
  function pickSearch(i) { const it = sHits[i]; if (!it) return; sIn.value = ''; closeSearch(); sIn.blur(); it.go(); }
  on(sIn, 'input', renderSearch);
  on(sIn, 'focus', () => { if (sIn.value.trim()) renderSearch(); });
  on(sIn, 'keydown', (e) => {
    if (e.key === 'Escape') { if (!sPop.hidden) { e.stopPropagation(); closeSearch(); } else sIn.value = ''; return; }
    if (sPop.hidden || !sHits.length) return;
    if (e.key === 'ArrowDown') { e.preventDefault(); sIdx = (sIdx + 1) % sHits.length; syncSearchSel(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); sIdx = (sIdx - 1 + sHits.length) % sHits.length; syncSearchSel(); }
    else if (e.key === 'Enter') { e.preventDefault(); pickSearch(sIdx); }
  });
  on(sPop, 'pointerdown', (e) => e.preventDefault());
  on(sPop, 'click', (e) => { const b = e.target.closest('[data-sr]'); if (b) pickSearch(+b.dataset.sr); });
  on(sIn, 'blur', () => setTimeout(() => { if (document.activeElement !== sIn) closeSearch(); }, 120));

  /* ---------------- Store sync ---------------- */
  // Background sync runs every few seconds; each section re-renders only when its own data changed,
  // so open previews, focus and scroll positions survive.
  const sigs = {};
  const changed = (key, val) => { const s = JSON.stringify(val ?? null); if (sigs[key] === s) return false; sigs[key] = s; return true; };
  let canvasStale = false;
  let lastToast = ''; let lastErr = ''; let lastCopy = null; let lastWs = null; let lastCanvasSig = '';
  function render(first) {
    const d = D(); const pr = project();
    syncTheme();
    if (ws() !== lastWs) {
      // Project switched (by hand or by auto-follow): finish the open note on its own draft first,
      // and swap the workshop form to the new project's saved draft instead of leaving it null.
      if (openId) closePop(false);
      boardFor = '';
      lastWs = ws(); stagePage = null; lastCanvasSig = '';
      prep = root.dataset.prep ? newPrep() : null;
      if (prep) renderPrep();
      if (ws()) actions.loadCanvas();
    } else {
      const cs = JSON.stringify(pr.canvas_summary || null);
      const changed = ws() && lastCanvasSig && cs !== lastCanvasSig;
      lastCanvasSig = cs; // loadCanvas can synchronously trigger another render.
      if (changed) {
        if (openId) canvasStale = true; // reload once the editor closes
        else actions.loadCanvas();
      }
    }
    if (!lastCanvasSig) lastCanvasSig = JSON.stringify(pr.canvas_summary || null);
    const live = { ...pr, canvas_summary: undefined };
    const ovKey = [S.canvas, live, d.saved_projects, d.spokesperson, d.habits, d.project_habits, d.live_session, d.debug_log, d.custom_tools, d.design_tools, (d.packs || []).length, [...ui.skipTodos]];
    if (changed('overview', ovKey) || first) {
      renderDrafts(); renderChart(false); renderProjects(); renderTodos(); renderBackupCard();
      layout(!first);
      if (openModalEl === MODALS.ready) renderReady();
      if (openModalEl === MODALS.report) renderReport();
      if (openModalEl === MODALS.quality) renderQualityModal();
      if (openModalEl === MODALS.debug) renderDebugModal();
      if (openModalEl === MODALS.city) setCityTab(pr.prompt_audit_enabled ? cityTab : 'code');
    }
    if (changed('canvas', [S.canvas]) && ui.view === 'canvas') renderBoard();
    if (changed('packs', [d.packs, root.dataset.theme]) || first) {
      ui.picks = ui.picks.filter((k) => packBy(k));
      renderGallery(); renderTray();
    }
    if (changed('tools', [d.design_tools, d.custom_tools]) || first) { renderTools(); if (openModalEl === MODALS.app) renderDrawer(); }
    if (changed('settings', [pr.modules, pr.manual, pr.preset, pr.sealed, pr.seal_missing, pr.profile_exists, pr.loaded, pr.package_label, pr.requested_tier, d.prefs, d.debug_log, d.delivery_route, d.task_routing, S.hostCapabilities, S.targetChannels, S.selectedChannelId, d.spokesperson?.learning_mode]) || first) { renderChecks(); renderLearn(); }
    if (changed('habits', [d.habits, d.project_habits, d.spokesperson?.candidates, d.spokesperson?.learning_mode, ui.scopePick]) || first) renderHabits();
    if (S.toastText && S.toastText !== lastToast) toast(S.toastText);
    lastToast = S.toastText;
    if (S.errorMessage && S.errorMessage !== lastErr) toast(S.errorMessage, null, true);
    lastErr = S.errorMessage;
    const cf = S.copyFallbackModal;
    if (cf && cf !== lastCopy) openCopy(cf.label ? `手动发送：${cf.label}` : '手动发送', cf.text, cf.reason);
    else if (!cf && lastCopy && openModalEl === MODALS.copy) closeModal(true);
    lastCopy = cf;
    const routeView = ROUTE_TO_VIEW[S.route];
    if (routeView && routeView !== lastRouteView) { lastRouteView = routeView; if (!first && routeView !== ui.view) go(routeView); }
  }
  let lastRouteView = ROUTE_TO_VIEW[S.route] || 'home';
  const unsubscribe = actions.subscribe ? actions.subscribe(() => { S = getState(); render(false); }) : null;

  /* ---------------- Boot ---------------- */
  const savedPicks = lsGet('maus-studio-picks');
  ui.picks = Array.isArray(savedPicks) ? savedPicks.filter((k) => typeof k === 'string') : [];
  syncMotion();
  render(true);
  go(lastRouteView, true);
  if (ui.picks.length && ui.view === 'styles') { trayWrap.hidden = false; trayWrap.classList.add('is-on'); }

  return () => {
    if (typeof unsubscribe === 'function') unsubscribe();
    cleanups.forEach((fn) => fn());
    clearTimeout(toastTimer); clearTimeout(tipTimer);
    root.style.overflow = '';
    rootEl.innerHTML = '';
  };
}
