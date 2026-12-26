import {
  applyDraftModuleChange,
  applyDraftTier,
  buildSealedChangePrompt,
  createBaseDraft,
  isDraftDirty,
} from '../../core/sealed-draft.js';
import { getLang, joinClauses, joinList, tr } from '../../core/i18n.js';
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
let NAV, TITLES, TRACK, HARNESS_LABEL, MODULES, TIER_NAME, KIND, TOOL_CATS, PRICING, PAGE_KINDS, LAYERS, AXES, AV_BASE;
// Built at mount, so a language switch picks up the new words.
function loadWords() {
  NAV = [
    ['home', tr('Overview'), '<path d="M5 20V11M12 20V5M19 20v-6"/>'],
    ['canvas', tr('Canvas'), '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M9 21h6M12 17v4"/>'],
    ['styles', tr('Styles'), '<rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/>'],
    ['tools', tr('Tools'), '<path d="M14.5 6.5a3.5 3.5 0 0 0 4.6 4.6l-7.6 7.6a2.2 2.2 0 0 1-3.1-3.1l7.6-7.6z"/><path d="M5 5l3 3"/>'],
    ['settings', tr('Settings'), '<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="2.2"/><circle cx="15" cy="17" r="2.2"/>'],
  ];
  TITLES = { home: tr('Overview'), canvas: tr('Canvas@@title'), styles: tr('Style gallery'), tools: tr('Toolbox'), settings: tr('Settings') };
  TRACK = {
    prod: { name: tr('Product'), src: tr('Is it worth having?') },
    fe: { name: tr('Front end@@score'), src: tr('Blind review of real browser screenshots') },
    eng: { name: tr('Engineering'), src: tr('Code and tests, not the product') },
    arch: { name: tr('Structure'), src: tr('Module dependencies and one-way boundaries') },
    prompt: { name: tr('Prompt audit'), src: tr('Text written for AI') },
  };
  HARNESS_LABEL = { auto: tr('Auto'), claude: 'Claude Code', codex: 'Codex', antigravity: 'Antigravity' };
  MODULES = [
    { id: 'gate', name: tr('Commit checks'), note: tr('Code rules, syntax and tests'), group: 'core' },
    { id: 'delivery', name: tr('Real run check'), note: tr('Runs the tests before delivery'), group: 'core' },
    { id: 'critique', name: tr('Plan and scope check'), note: tr('Checks the scope before work starts'), group: 'core', levels: ['brief', 'full'], levelNames: [tr('Brief'), tr('Full')] },
    { id: 'review', name: tr('Independent review'), note: tr('A second view to catch rework'), group: 'core' },
    { id: 'structure', name: tr('Module boundaries'), note: tr('Keeps modules from tangling'), group: 'core' },
    { id: 'security', name: tr('Secret scan'), note: tr('Stops secrets before a commit'), group: 'core', levels: ['light', 'full'], levelNames: [tr('Basic'), tr('Full')] },
    { id: 'ui', name: tr('Design and visual check'), note: tr('Contrast, overflow, overlapping text'), group: 'addon' },
    { id: 'prompt', name: tr('Docs and prompt size'), note: tr('Keeps rule files short'), group: 'addon' },
  ];
  TIER_NAME = { explore: tr('Explore'), light: tr('Light'), medium: tr('Standard'), heavy: tr('Strict'), custom: tr('Custom') };
  KIND = { fe: tr('Front end'), eng: tr('Back end') };
  TOOL_CATS = { all: tr('All'), design: tr('Design'), assets: tr('Components and assets'), motion: tr('Motion and video'), memory: tr('Memory'), other: tr('Other') };
  PRICING = {
    'open-source-free': tr('Free, open source'), 'open-source-free-optional-pro': tr('Free, open source · optional Pro'), 'host-built-in': tr('Built into the client'),
    'free-capped': tr('Free with limits'), 'free-tier-and-open-ecosystem': tr('Has a free tier'), 'freemium-or-paid': tr('Free / paid'),
    'freemium-or-subscription': tr('Free / subscription'), 'freemium-quota': tr('Free with limits'), 'freemium-quota-or-paid-seat': tr('Free quota / paid seats'),
  };
  PAGE_KINDS = { dash: tr('Dashboard'), canvas: tr('Canvas or editor'), gallery: tr('Gallery or showcase'), list: tr('List or table'), settings: tr('Settings or preferences'), landing: tr('Landing'), pricing: tr('Pricing'), form: tr('Form or flow'), article: tr('Article'), generic: tr('General') };
  LAYERS = [['color', tr('Color')], ['type', tr('Type')], ['layout', tr('Layout')], ['motion', tr('Motion')]];
  AXES = [
    ['contrast', tr('Contrast'), 'Contrast', tr('Soft'), tr('Strong'), '<i class="a" style="left:14%;top:24%;width:32%;height:52%"></i><i class="b" style="left:54%;top:24%;width:32%;height:52%"></i>', 'ax-c'],
    ['finish', tr('Finish'), 'Finish', tr('Handmade'), tr('Polished'), '<i style="left:16%;top:20%;width:68%;height:60%"></i>', 'ax-f'],
    ['density', tr('Density'), 'Density', tr('Airy'), tr('Compact'), null, 'ax-d'],
    ['weight', tr('Visual weight'), 'Visual weight', tr('Light@@weight'), tr('Heavy'), '<i style="left:16%;top:30%;width:68%"></i><i style="left:16%;top:62%;width:44%"></i>', 'ax-w'],
    ['tone', tr('Tone'), 'Tone', tr('Playful'), tr('Calm'), '<i class="a" style="left:16%;top:22%;width:30%;height:48%"></i><i class="b" style="left:52%;top:36%;width:30%;height:48%"></i>', 'ax-t'],
  ];
  AV_BASE = [tr('Body text contrast of at least 4.5:1'), tr('No overflowing, overlapping or cut-off text'), tr('No fake data or fake buttons posing as real features'), tr('Real assets for the main visual, not CSS color blocks'), tr('No cards inside cards'), tr('Interactive elements have hover, pressed, loading and error states'), tr('No sideways scrolling on narrow screens'), tr('Only fades when the system asks for reduced motion'), tr('No empty explanatory copy')];
}
const ROLE_CAT = {
  design_reader: 'design', canvas_open: 'design', canvas_ai: 'design', canvas_ide: 'design', design_skill: 'design',
  assets_open: 'assets', brand_assets: 'assets', components_open: 'assets', components_blocks: 'assets', visual_assets: 'assets',
  motion_skill: 'motion', video_motion: 'motion',
};
const TOOL_COLORS = ['#4f54e0', '#0f766e', '#b45309', '#7c3aed', '#2563eb', '#be185d', '#475569', '#15803d', '#c2410c', '#0e7490'];
const KIND_WORDS = [
  ['landing', /首页|落地|主页|landing|home/i], ['pricing', /定价|价格|套餐|pricing/i], ['settings', /设置|偏好|配置|setting/i],
  ['dash', /看板|总览|仪表|数据|统计|dashboard/i], ['canvas', /画板|画布|编辑器|editor|canvas/i], ['gallery', /画廊|相册|展示|作品|gallery/i],
  ['list', /列表|归档|表格|清单|list|table/i], ['form', /表单|注册|登录|收银|结账|支付|form|checkout|login/i], ['article', /文章|阅读|博客|文档|article|blog|doc/i],
];
export const ROUTE_TO_VIEW = { welcome: 'home', styles: 'styles', styleDetail: 'styles', interaction: 'canvas', tools: 'tools', project: 'settings' };
const CK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" aria-hidden="true"><path d="m5 12 5 5 9-10"/></svg>';
const MOTION_KEY = 'maus-studio-motion';

function parseViewport(vp) {
  const m = /^(\d{3,4})x(\d{3,4})$/.exec(String(vp || ''));
  return m ? { w: Number(m[1]), h: Number(m[2]) } : { w: 1440, h: 900 };
}
function vpLabel(vp) {
  const { w } = parseViewport(vp);
  return w <= 600 ? tr('Mobile {w}', { w }) : tr('Desktop {w}', { w });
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
  if (min < 1) return tr('just now');
  if (min < 60) return tr('{min} min ago', { min });
  if (min < 60 * 24) return tr('{x1} h ago', { x1: Math.round(min / 60) });
  if (min < 60 * 24 * 7) return tr('{x1} d ago', { x1: Math.round(min / 1440) });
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

export function startWorkshop(rootEl, getState, actions, startView = '') {
  loadWords();
  rootEl.innerHTML = SHELL.replace(/\{\{(.+?)\}\}/g, (_, key) => tr(key));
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
    view: 'home', boardIdx: 0, boardZoom: 1, boardCompare: false, track: 'prod', cat: 'all', picks: [], skipTodos: new Set(), picked: {}, sent: new Set(),
    habKind: 'all', habScope: 'all',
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
    return (p && p.name) || baseName(ws()) || tr('No project selected');
  };
  const packs = () => (D().packs || []).map((p) => (p.en && getLang() === 'en' ? { ...p, ...p.en } : p));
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
    $$('[data-motion-toggle]').forEach((b) => { b.setAttribute('aria-pressed', String(off)); b.title = off ? tr('Turn on full motion') : tr('Turn off full motion'); b.setAttribute('aria-label', b.title); });
    $('#set-motion').setAttribute('aria-checked', String(!off));
  }
  function setMotion(pref) { motionPref = pref; lsSet(MOTION_KEY, pref); syncMotion(); toast(pref === 'off' ? tr('Saved: full motion off') : tr('Saved: full motion on')); }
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
  // Copied text has not reached the conversation yet, so only a real send clears a card.
  const reallySent = async (text, what) => { const res = await actions.deliverPrompt(text, what); return Boolean(res?.ok && res.method !== 'clipboard'); };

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
    const slide = (d) => (horiz ? `translateX(${d}px)` : `translateY(${d}px)`);
    if (prev === 'styles' && trayWrap.classList.contains('is-on')) {
      const ta = trayWrap.animate([{ transform: 'translate(-50%, 0)', opacity: 1 }, { transform: 'translate(-50%, 130%)', opacity: 0 }], { duration: 220, easing: EASE_IN_QUINT, fill: 'forwards' });
      trayWrap.hidden = false; ta.finished.then(() => { if (ui.view !== 'styles') trayWrap.hidden = true; ta.cancel(); }).catch(ignoreAbort);
    }
    const units = viewUnits(from, horiz, sign);
    from.style.marginTop = `${-scrollY}px`;
    from.classList.add('is-leaving');
    const exits = units.map((el, i) => {
      const k = Math.min(i, 5);
      return el.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: slide(-sign * (26 + k * 6)) }], { duration: 150 + k * 14, delay: k * 12, easing: EASE_IN_QUINT, fill: 'forwards' });
    });
    exits.push(from.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 240, easing: EASE_IN_QUINT, fill: 'forwards' }));
    leaving = { el: from, anims: exits };
    title.textContent = TITLES[view];
    afterSwap(view, prev);
    navRun.push(title.animate([{ opacity: 0, transform: slide(sign * 10) }, { opacity: 1, transform: 'none' }], { duration: 380, easing: EASE_OUT_EXPO }));
    navRun.push(to.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, delay: 60, easing: 'ease-out', fill: 'backwards' }));
    viewUnits(to, horiz, sign).forEach((el, i) => {
      const k = Math.min(i, 8);
      navRun.push(el.animate([{ opacity: 0, transform: slide(sign * (40 + k * 4)) }, { opacity: 1, transform: 'none' }], { duration: 420 + k * 14, delay: 70 + k * 24, easing: EASE_OUT_EXPO, fill: 'backwards' }));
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
    stage.innerHTML = ('<span class="dv-wait">' + tr('Loading preview…') + '</span>');
    actions.readDraftPreview(d.id).then((pv) => {
      if (!pv) { stage.innerHTML = ('<span class="dv-wait">' + tr('No preview to show') + '</span>'); return; }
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

  /* ---------------- Drafts ---------------- */
  let boxTab = 'ready';
  function renderReadyLink() {
    const r = readyDrafts().length, a = archivedDrafts().length;
    const label = r ? tr('Drafts · {r} ready', { r }) : tr('Drafts {a}', { a });
    $$('[data-box-link]').forEach((b) => { b.hidden = r + a === 0; b.querySelector('.t').textContent = label; });
  }
  function renderDrafts() {
    renderReadyLink();
    const n = drafts().length;
    $$('[data-draft-dot]').forEach((el) => { el.hidden = n === 0; });
    $('#draft-row').hidden = n === 0;
    $('#draft-n').textContent = tr('{n} page {n|draft|drafts} to review', { n });
  }
  async function moveDraft(status) {
    const d = curDraft(); if (!d) return;
    if (openId) await closePop(false);
    const slot = ui.boardCompare ? $('#compare-grid') : frame;
    const up = status === 'ready';
    const out = anim(slot, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: `translateY(${up ? -14 : 14}px) scale(0.98)` }], { duration: 240, easing: EASE_IN, fill: 'forwards' }, [{ opacity: 1 }, { opacity: 0 }]);
    const res = await actions.setDraftStatus([d.id], status);
    await out.finished.catch(ignoreAbort);
    out.cancel();
    if (!res.ok) return;
    render();
    layout(true);
    const left = annsOf(d.id).filter((a) => !a.sent).length;
    const tail = left ? tr('. {left} {left|note|notes} not sent yet; undo to send {left|it|them} first', { left }) : '';
    toast(up ? tr('“{title}” approved and moved to Ready{tail}', { title: d.title, tail }) : tr('“{title}” archived{tail}', { title: d.title, tail }), () => actions.setDraftStatus([d.id], 'review'));
  }
  on(rootEl, 'click', (e) => { const b = e.target.closest('[data-draft-act]'); if (b) moveDraft(b.dataset.draftAct === 'approve' ? 'ready' : 'archived'); });

  /* ---------------- Ready box ---------------- */
  function renderReady() {
    const ready = readyDrafts(), arch = archivedDrafts();
    $('#bt-ready').textContent = tr('Ready {n}', { n: ready.length }); $('#bt-archived').textContent = tr('Archived {n}', { n: arch.length });
    $$('[data-btab]').forEach((b) => { const sel = b.dataset.btab === boxTab; b.setAttribute('aria-selected', String(sel)); b.tabIndex = sel ? 0 : -1; });
    const isReady = boxTab === 'ready'; const list = isReady ? ready : arch;
    $('#rd-acts').hidden = !isReady;
    $('#rd-list').setAttribute('aria-labelledby', isReady ? 'bt-ready' : 'bt-archived');
    $('#rd-list').innerHTML = list.length ? list.map((d) => `<li class="rd" data-rd="${esc(d.id)}"><span class="rd-thumb" data-rd-thumb="${esc(d.id)}"></span>
      <span style="min-width:0"><strong>${esc(d.title)}</strong><small>${esc([d.page, vpLabel(d.viewport), d.updated_at ? fmtDay(d.updated_at) : ''].filter(Boolean).join(' · '))}</small></span>
      <span class="acts"><button class="chip ${isReady ? 'is-ghost' : ''}" type="button" data-rd-back="${esc(d.id)}">${isReady ? tr('Back to review') : tr('Restore to review')}</button>${isReady ? `<button class="chip" type="button" data-rd-send="${esc(d.id)}">${tr('Send to build')}</button>` : ''}</span></li>`).join('')
      : `<li class="rd"><small>${isReady ? tr('Nothing ready to build') : tr('Nothing archived')}</small></li>`;
    list.forEach((d) => { const t = $(`[data-rd-thumb="${CSS.escape(d.id)}"]`); if (t) t.appendChild(previewNode(d)); });
    $('#rd-send-all').disabled = !list.length;
    $('#rd-send-all').textContent = list.length > 1 ? tr('Send all to build ({n})', { n: list.length }) : tr('Send to build');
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
      if (res.ok) { renderReady(); toast(tr('“{title}” is back in review', { title: d.title })); }
      return;
    }
    const bt = e.target.closest('[data-btab]'); if (bt) { boxTab = bt.dataset.btab; renderReady(); bt.focus(); return; }
    if (send) sendReady(allDrafts().filter((d) => d.id === send.dataset.rdSend));
  });
  on($('#rd-send-all'), 'click', () => sendReady(readyDrafts()));

  /* ---------------- Overview: review chart ---------------- */
  function reviews(t = ui.track) {
    return (project().review_history || []).filter((r) => r.track === t).map((r) => ({
      s: r.score == null ? null : Math.round((r.score / (r.max_score || 10)) * 100) / 10,
      product: r.product || null,
      prompt: r.prompt || null,
      old: (r.track === 'prod' && !r.product) || (r.track === 'prompt' && !r.prompt),
      d: fmtDay(r.updated_at) || tr('Round {round}', { round: r.round }),
      sum: r.summary || '',
      status: r.status || '',
      round: r.round,
      since: r.commits_since || 0,
      changed: Array.isArray(r.changed) ? r.changed : [],
      changedN: r.changed_count || 0,
      scope: r.scope || '',
      report_path: r.report_path || '',
      dimensions: Array.isArray(r.dimensions) ? r.dimensions : [],
      finding_counts: r.finding_counts && typeof r.finding_counts === 'object' ? r.finding_counts : null,
    }));
  }
  const failed = (r) => /^(block|unshippable|needs_decision|fail|revise)/i.test(r.status);
  const RESULT = () => ({ KEEP: [tr('Worth continuing'), ''], NARROW: [tr('Narrow it down'), 'is-amber'], SCRIPT: [tr('Use a small script'), 'is-amber'], SWITCH: [tr('Use an existing one'), 'is-amber'], STOP: [tr('Better to stop'), 'is-amber'], UNSURE: [tr('Too early to say'), 'is-idle'], SOUND: [tr('Holds up'), ''], NEEDS_WORK: [tr('Needs work'), 'is-amber'], UNTESTED: [tr('Only read so far'), 'is-idle'] });
  const unscored = () => (ui.track === 'prompt' ? tr('Not tried yet') : tr('Not compared yet'));
  const outdated = (r) => r.old || (ui.track !== 'prod' && (r.since > 0 || r.changedN > 0));
  const scoreText = (r) => (r.s == null ? '—' : r.s.toFixed(1));
  /** The round before this one, when both have a total on the same scale. */
  const before = (list, i) => { const p = list[i - 1]; return p && p.s != null && list[i].s != null && p.old === list[i].old ? p : null; };
  function resultOf(r) { return r.old ? [tr('Old scale'), 'is-idle'] : outdated(r) ? [tr('Needs an update'), 'is-idle'] : RESULT()[r.status] || (failed(r) ? [tr('Did not pass'), 'is-amber'] : null); }
  const sinceText = (r) => (r.changedN ? tr('{n} {n|file|files} changed since this review', { n: r.changedN }) : r.since ? tr('{n} {n|commit|commits} since this review', { n: r.since }) : '');
  const SCOPE = () => ({ change: tr('This change only'), repo: tr('Whole repository') });
  const fileList = (names, total) => names.slice(0, 3).join(', ') + (total > 3 ? ` ${tr('and {n} more', { n: total - 3 })}` : '');
  const QUESTION = () => ({ used: tr('Already used'), demand: tr('People would want it'), stay: tr('Users stay'), edge: tr('Better than existing projects'), script: tr('Beats a small script'), real: tr('Features are needed'), focus: tr('No bloat'), flow: tr('Core workflow works'), ease: tr('Easy to use'), agree: tr('No contradictions'), reach: tr('Every rule gets read'), clear: tr('Clear instructions'), current: tr('Up to date'), tested: tr('Tried on real tasks'), lean: tr('Not wordy'), useful: tr('Results get better'), fires: tr('Steps in only when needed'), followed: tr('Rules are followed'), cost: tr('Worth the cost') })
  const byAnswers = () => ['prod', 'prompt'].includes(ui.track);
  const BASIS = () => ({ observed: tr('Tried'), inferred: tr('Inferred'), none: tr('No evidence') });
  const KIND = () => ({ real: tr('Needed'), fake: tr('Not needed'), vanity: tr('Only looks good'), missing: tr('Missing'), fantasy: tr('Not possible') });
  const FINDING = () => ({ clash: tr('Contradiction'), dead: tr('Dead pointer'), unread: tr('Never read'), repeat: tr('Said twice'), vague: tr('Vague'), stale: tr('Outdated'), long: tr('Too long') });
  const LEDGER = () => ({ useful: tr('Useful'), same: tr('No difference'), harmful: tr('Harmful'), unsure: tr('Cannot tell'), untested: tr('Not tried') });
  const tally = (t) => (t ? `${t[0]}/${t[1]}` : '—');
  /** The counts behind one prompt answer, in place of a sentence the reviewer would have to write. */
  function promptWhy(p, id) {
    const { with: a, without: b } = p.runs;
    const each = (s, k) => s[k] / s.passed[1];
    const price = (s) => each(s, 'usd').toFixed(each(s, 'usd') < 0.1 ? 3 : 2);
    if (id === 'useful' && a) return tr('With the rules {a}, without {b}', { a: tally(a.passed), b: tally(b.passed) });
    if (id === 'fires') return [p.fires.should && tr('Started when needed {n}', { n: tally(p.fires.should) }), p.fires.quiet && tr('Stayed out when not {n}', { n: tally(p.fires.quiet) })].filter(Boolean).join(' · ');
    if (id === 'followed' && p.followed) return tr('Kept {n}', { n: tally(p.followed) });
    if (id === 'cost' && a) return [a.usd && b.usd && `$${price(a)} / $${price(b)}`, a.seconds && b.seconds && tr('{a} s / {b} s', { a: Math.round(each(a, 'seconds')), b: Math.round(each(b, 'seconds')) })].filter(Boolean).join(' · ') + tr(' per run, with / without');
    return '';
  }
  const adviceLine = (a, name) => `- ${name ? `${name}: ` : ''}${a.text}${a.done ? ` ${tr('Done when: {done}', { done: a.done })}` : ''}${(a.links || []).map((l) => ` ${l.url}`).join('')}`;
  const adviceText = (r, kind) => [...((r.product || r.prompt)?.advice || []).map((a) => [a, '']), ...(r.prompt?.findings || []).filter((f) => f.fix).map((f) => [{ kind: 'fix', text: `${f.problem} (${f.at.join(' / ')}) → ${f.fix}` }, FINDING()[f.kind]]), ...r.dimensions.flatMap((dm) => (dm.advice || []).map((a) => [a, QUESTION()[dm.name] || dm.name]))]
    .filter(([a]) => a.kind === kind).map(([a, name]) => adviceLine(a, name)).join('\n');
  const anyReviews = () => (project().review_history || []).length > 0;
  function miniTip(r, i, list) {
    const prev = before(list, i); const delta = prev ? r.s - prev.s : null;
    return esc(tr('Round {x1} · {d} · {x3}{x4}|{sum}', { x1: i + 1, d: r.d, x3: scoreText(r), x4: delta == null ? '' : ` (${delta >= 0 ? '+' : ''}${delta.toFixed(1)})`, sum: r.sum || tr('No summary') }));
  }
  function barHTML(r, i, list) {
    const isLast = i === list.length - 1;
    const minS = Math.min(...list.filter((x) => x.s != null).map((x) => x.s));
    const cls = outdated(r) || r.s == null ? '' : failed(r) || r.s < 6 ? 'is-low' : isLast ? 'is-focus' : (r.s === minS && list.length > 2 ? 'is-low' : '');
    return `<button type="button" role="listitem" class="bar ${cls}" data-round="${i}" data-tip="${miniTip(r, i, list)}" aria-label="${tr('Round {x1}, {d}, score {s}. Open report', { x1: i + 1, d: esc(r.d), s: scoreText(r) })}" aria-haspopup="dialog" aria-controls="m-report"><div class="bar-plot"><span class="bar-val">${scoreText(r)}</span><div class="bar-fill" style="height:${(r.s || 0) * 10}%"></div></div><div class="bar-lbl">${isLast ? tr('Latest') : tr('Round {x1}@@axis', { x1: i + 1 })}<span class="num">${esc(r.d)}</span></div></button>`;
  }
  let barsPinned = true;
  function syncBarsFade() { const sc = $('#bars-old'); sc.classList.toggle('fade-l', sc.scrollLeft > 2); }
  function renderChart(animate) {
    const activeTracks = ['prod', 'fe', 'eng', 'arch', 'prompt'].filter((k) => k === 'prod' || (k === 'prompt' && project().modules?.includes('prompt')) || reviews(k).length > 0);
    if (!activeTracks.includes(ui.track)) ui.track = 'prod';
    $('#track-seg').style.setProperty('--n', String(activeTracks.length));
    $$('#track-seg [data-track]').forEach((b) => {
      const k = b.dataset.track;
      b.hidden = !activeTracks.includes(k);
      b.setAttribute('aria-pressed', String(k === ui.track));
    });
    syncSlides(animate);
    const list = reviews();
    const has = list.length > 0;
    $('#bars').hidden = !has; $('#track-empty').hidden = has; $('#track-start').hidden = has || !byAnswers(); $('#open-report').hidden = !has;
    if (!has) { $('#big-stat').textContent = '—'; $('#stat-note').textContent = ''; $('#trend-badge').innerHTML = ''; return; }
    const last = list[list.length - 1];
    const result = resultOf(last); const due = outdated(last); const blank = last.s == null; const lost = due || blank || failed(last);
    $('#big-stat').classList.toggle('is-word', lost);
    $('#big-stat').innerHTML = blank ? `${unscored()}<small>${result ? result[0] : ''}</small>` : lost ? `${result[0]}<small>${due ? tr('Last time {s}', { s: last.s.toFixed(1) }) : `${last.s.toFixed(1)} / 10`}</small>` : `${last.s.toFixed(1)}<small>/ 10</small>`;
    $('#stat-note').textContent = [sinceText(last), last.sum].filter(Boolean).join(' · ');
    let streak = 0;
    for (let i = list.length - 1; before(list, i) && list[i].s > list[i - 1].s; i--) streak++;
    const badge = $('#trend-badge');
    if (result && !lost) badge.innerHTML = `<span class="sq ${result[1]}"></span>${result[0]}`;
    else if (due || blank || (lost && list.length < 2)) badge.innerHTML = '';
    else if (streak >= 2) badge.innerHTML = `<span class="sq"></span>${tr('Up {streak} rounds in a row', { streak })}`;
    else if (before(list, list.length - 1)) { const diff = last.s - list[list.length - 2].s; badge.innerHTML = `<span class="sq ${diff < 0 ? 'is-amber' : ''}"></span>${diff >= 0 ? '+' : '−'}${Math.abs(diff).toFixed(1)}`; }
    else badge.innerHTML = ('<span class="sq"></span>' + tr('First'));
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

  const startAudit = () => sendToChat(tr('[MAUS Studio {name}: start]\nProject: {x1}\nFollow `procedures/{file}` on the current version, back every score with evidence, and record it with record_review_score. Change nothing yet.', { x1: ws(), name: TRACK[ui.track].name, file: ui.track === 'prod' ? 'product-score.md' : 'prompt-check.md' }), TRACK[ui.track].name);
  on($('#track-start'), 'click', startAudit);

  let rpIdx = 0;
  let rpReportCache = {};
  function renderReport() {
    const list = reviews(); const r = list[rpIdx]; if (!r) return;
    const prev = before(list, rpIdx); const delta = prev ? r.s - prev.s : null;
    const T = TRACK[ui.track];
    const box = $('#rp-box');
    if (!$('#rp-slide')) box.innerHTML = '<div class="rp-rail"></div><div class="rp-slide" id="rp-slide"></div>';
    const rail = $('.rp-rail', box); const heldSide = rail.contains(document.activeElement) ? document.activeElement.dataset.rpSide : '';
    rail.innerHTML = trackSides().map((k, i) => `<button class="rp-side" type="button" data-rp-side="${i ? 1 : -1}" aria-label="${tr('View {name}', { name: TRACK[k].name })}" data-tip="${esc(TRACK[k].name)}"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${i ? 'm9 5 7 7-7 7' : 'm15 5-7 7 7 7'}"/></svg></button>`).join('');
    if (heldSide) $(`[data-rp-side="${heldSide}"]`, rail)?.focus({ preventScroll: true });
    const linksHtml = (a) => (a.links || []).map((l) => `<button class="adv-link" type="button" data-rp-url="${esc(l.url)}">${esc(l.title)} ↗</button>`).join('');
    const sec = (title, body) => `<div class="rp-sec"><small>${title}</small>${body}</div>`;
    const pd = r.product; const pp = r.prompt; const next = (pd || pp)?.advice || [];
    const adviceHtml = next.length ? sec(tr('What to do next'), `<ul class="rp-list is-tagged">${next.map((a) => `<li><span class="sev">${a.kind === 'fix' ? tr('Change') : tr('Find out')}</span><span>${esc(a.text)}${a.done ? `<em>${esc(tr('Done when: {done}', { done: a.done }))}</em>` : ''}${linksHtml(a)}</span></li>`).join('')}</ul>`) : '';
    const findingsHtml = pp?.findings.length ? sec(tr('Problems found by reading'), `<ul class="rp-list is-tagged">${pp.findings.map((f) => `<li><span class="sev ${f.basis === 'observed' ? 'must' : ''}">${FINDING()[f.kind]}</span><span>${f.basis === 'observed' ? '' : `${tr('Suspected')} · `}${esc(f.problem)}${f.fix ? `<b> → ${esc(f.fix)}</b>` : ''}${f.at.map((a) => `<em>${esc(a)}</em>`).join('')}</span></li>`).join('')}</ul>`) : '';
    const ledgerHtml = pp?.ledger.length ? sec(tr('Rule ledger'), `<ul class="rp-list is-tagged">${pp.ledger.map((l) => `<li><span class="sev ${['same', 'harmful'].includes(l.verdict) ? 'must' : ''}">${LEDGER()[l.verdict]}</span><span><b>${esc(l.group)}</b>${l.with && l.without ? ` · ${tr('With the rules {a}, without {b}', { a: tally(l.with), b: tally(l.without) })}` : ''}${l.note ? `<em>${esc(l.note)}</em>` : ''}</span></li>`).join('')}</ul>`) : '';
    const factsHtml = pp?.facts.files ? sec(tr('Size'), `<p class="rp-guess">${tr('About {first} tokens read at every start · {files} files in all', { first: pp.facts.first, files: pp.facts.files })}</p>`) : '';
    const compareHtml = pd?.compare.length ? sec(tr('Same task, compared'), pd.compare.map((c) => {
      const other = c.with === 'script' ? tr('Small script') : c.name || tr('Existing project');
      return `<div class="rp-cmp"><b>${esc(c.task)}</b><dl><dt>${tr('This project')}</dt><dd>${esc(c.ours)}</dd><dt>${c.url ? linksHtml({ links: [{ url: c.url, title: other }] }) : esc(other)}</dt><dd>${esc(c.theirs)}</dd>${c.gap ? `<dt>${tr('Difference')}</dt><dd class="gap">${esc(c.gap)}</dd>` : ''}</dl></div>`;
    }).join('')) : '';
    const needed = (pd?.features || []).filter((f) => f.kind === 'real').map((f) => f.name);
    const featureHtml = pd?.features.length ? sec(tr('Are the features needed?'), `<ul class="rp-list is-tagged">${pd.features.filter((f) => f.kind !== 'real').map((f) => `<li><span class="sev must">${KIND()[f.kind]}</span><span><b>${esc(f.name)}</b> · ${esc(f.action)}<em>${esc(f.evidence)}</em></span></li>`).join('')}${needed.length ? `<li><span class="sev">${KIND().real}</span><span>${esc(needed.join(' · '))}</span></li>` : ''}</ul>`) : '';
    const marketHtml = pd?.market ? sec(tr('Market guess · not scored'), `<p class="rp-guess">${esc(pd.market)}</p>`) : '';
    const dimsHtml = r.dimensions.length
      ? `<div class="rp-sec"><small>${tr('By dimension')}</small><div class="rp-dims">${r.dimensions.map((dm) => {
        const none = dm.score == null; const val = Math.max(0, Math.min(10, Number(dm.score) || 0));
        return `<span>${byAnswers() ? QUESTION()[dm.name] || esc(dm.name) : esc(dm.name)}</span>${none ? `<span class="none">${unscored()}</span>` : `<span class="tr"><i class="${val < 6 ? 'lo' : ''}" style="--v:${val}"></i></span><span class="v num">${val.toFixed(1)}</span>`}${pp ? (none ? '' : `<span class="why">${esc(promptWhy(pp, dm.name))}</span>`) : dm.basis ? `<span class="why"><b>${BASIS()[dm.basis] || ''}</b>${esc(dm.evidence || '')}</span>` : ''}${(dm.advice || []).map((a) => `<span class="adv"><span class="sev">${a.kind === 'fix' ? tr('Change') : tr('Find out')}</span><span>${esc(a.text)}${(a.links || []).length ? "<br>" : ""}${(a.links || []).map((l) => `<button class="adv-link" type="button" data-rp-url="${esc(l.url)}">${esc(l.title)} ↗</button>`).join('')}</span></span>`).join('')}`;
      }).join('')}</div></div>`
      : '';
    const countsEntries = r.finding_counts ? Object.entries(r.finding_counts) : [];
    const countsHtml = countsEntries.length
      ? `<div class="rp-sec"><small>${tr('Issues by type')}</small><ul class="rp-list">${countsEntries.map(([k, v]) => `<li><span class="sev ${/block|high|crit|must/i.test(k) ? 'must' : ''}">${esc(k)}</span><span>${tr('{v} {v|item|items}', { v: esc(String(v)) })}</span></li>`).join('')}</ul></div>`
      : '';
    const rpKey = `${ws()}:${r.report_path}`;
    const loadedRep = r.report_path ? rpReportCache[rpKey] : null;
    const reportSec = r.report_path
      ? `<div class="rp-sec"><small>${tr('Full report · {report_path}', { report_path: esc(r.report_path) })}</small>${loadedRep
          ? (loadedRep.error
            ? `<p class="status is-err">${esc(loadedRep.error)}</p>`
            : `<pre class="rp-pre">${esc(loadedRep.content || '')}</pre>${loadedRep.truncated ? ('<small>' + tr('Shown up to 256 KiB') + '</small>') : ''}`)
          : ('<div><button class="chip" type="button" id="rp-full">' + tr('View full report') + '</button></div>')}</div>`
      : '';
    $('#rp-slide').innerHTML = `
      <div class="rp-head">
        <div class="k"><span>${esc(projName())}</span><span>·</span><span>${T.name}</span><span>·</span><span>${SCOPE()[r.scope] || T.src}</span></div>
        <div style="min-width:0"><h2 id="rp-title">${tr('Round {x1} · {d}', { x1: rpIdx + 1, d: esc(r.d) })}</h2><p class="lead"><b>${esc([(resultOf(r) || [])[0], sinceText(r)].filter(Boolean).join(' · '))}</b></p><p class="lead">${esc(r.sum || tr('This round has no summary'))}</p>${r.changed.length ? `<p class="lead">${esc(tr('Changed: {files}', { files: fileList(r.changed, r.changedN) }))}</p>` : ''}</div>
        <div class="rp-score">${r.s == null ? `<span class="is-word">${unscored()}</span>` : `${r.s.toFixed(1)}<small> / 10</small>`}<em class="${delta == null ? '' : delta >= 0 ? 'up' : 'down'}">${delta == null ? (rpIdx ? '' : tr('First review')) : tr('{x1}{x2} from last round', { x1: delta >= 0 ? '+' : '−', x2: Math.abs(delta).toFixed(1) })}</em></div>
      </div>
      ${adviceHtml}${findingsHtml}${compareHtml}${dimsHtml}${ledgerHtml}${factsHtml}${featureHtml}${marketHtml}${countsHtml}${reportSec}
      ${!byAnswers() && project().modules?.includes('structure') ? `<button class="city-score" type="button" data-city-open>${citySummary(project().structure, false)}</button>` : ''}
      <div class="rp-foot">
        <div class="nav"><button class="chip is-ghost" type="button" data-rp-step="-1" ${rpIdx === 0 ? 'disabled' : ''}>${tr('← Previous round')}</button><button class="chip is-ghost" type="button" data-rp-step="1" ${rpIdx === list.length - 1 ? 'disabled' : ''}>${tr('Next round →')}</button></div>
        <div class="nav">${rpIdx === list.length - 1 && r.old ? `<button class="chip is-primary" type="button" data-rp-again>${tr('Audit again')}</button>` : rpIdx === list.length - 1 && byAnswers() ? `${adviceText(r, 'look') ? `<button class="chip" type="button" data-rp-advice="look">${tr('Have the assistant research it')}</button>` : ''}${adviceText(r, 'fix') ? `<button class="chip is-primary" type="button" data-rp-advice="fix">${tr('Have the assistant change it')}</button>` : ''}` : rpIdx === list.length - 1 && !/^(pass|shippable|keep)$/i.test(r.status) && r.sum ? ('<button class="chip is-primary" type="button" id="rp-fix">' + tr('Have the assistant fix it') + '</button>') : ''}<button class="icon-btn x-btn" type="button" aria-label="${tr('Close')}" data-close><svg class="ic ic-sm" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>
      </div>`;
  }
  /** The reviewed tracks on the left and right of the open one; the row wraps around. */
  function trackSides() {
    const list = ['prod', 'fe', 'eng', 'arch', 'prompt'].filter((k) => reviews(k).length);
    const at = list.indexOf(ui.track);
    return list.length > 1 && at >= 0 ? [list[(at - 1 + list.length) % list.length], list[(at + 1) % list.length]] : [];
  }
  function slideTrack(dir) {
    const next = trackSides()[dir > 0 ? 1 : 0]; if (!next) return;
    const box = $('#rp-box'); const slide = $('#rp-slide'); const from = box.offsetHeight; const top = slide.offsetTop - box.scrollTop;
    $$('.rp-slide.is-leaving', box).forEach((n) => n.remove());
    const old = slide.cloneNode(true);
    [old, ...$$('[id]', old)].forEach((n) => n.removeAttribute('id'));
    old.classList.add('is-leaving'); old.inert = true; old.style.top = `${top}px`;
    hideTip(); ui.track = next; renderChart(true); rpIdx = reviews().length - 1; renderReport(); box.scrollTop = 0;
    if (still()) return;
    const move = { duration: 460, easing: EASE_OUT_EXPO };
    box.append(old);
    old.animate([{ transform: 'none', opacity: 1 }, { transform: `translateX(${-dir * 100}%)`, opacity: 0 }], move).finished.catch(() => {}).then(() => old.remove());
    slide.animate([{ transform: `translateX(${dir * 100}%)`, opacity: 0 }, { transform: 'none', opacity: 1 }], move);
    box.animate([{ height: `${from}px` }, { height: `${box.offsetHeight}px` }], move);
  }
  function openReport(i, trigger) { rpIdx = i; renderReport(); hideTip(); openModal('report', trigger); }
  on(rootEl, 'click', async (e) => {
    const b = e.target.closest('#bars .bar'); if (b) { openReport(+b.dataset.round, b); return; }
    if (e.target.closest('#open-report')) { openReport(reviews().length - 1, e.target.closest('#open-report')); return; }
    const st = e.target.closest('[data-rp-step]');
    if (st) { rpIdx = Math.max(0, Math.min(reviews().length - 1, rpIdx + +st.dataset.rpStep)); renderReport(); const again = $(`[data-rp-step="${st.dataset.rpStep}"]`); (again.disabled ? $('#rp-box [data-close]') : again).focus(); return; }
    const side = e.target.closest('[data-rp-side]');
    if (side) { slideTrack(+side.dataset.rpSide); return; }
    if (e.target.closest('#rp-full')) {
      const r = reviews()[rpIdx]; if (!r || !r.report_path) return;
      const btn = $('#rp-full'); if (btn) { btn.disabled = true; btn.textContent = tr('Loading…'); }
      const res = await actions.getReviewReport(r.report_path);
      rpReportCache[`${ws()}:${r.report_path}`] = res?.ok
        ? { content: res.content || '', truncated: Boolean(res.truncated) }
        : { error: res?.error || tr('Could not read the report.') };
      renderReport();
      return;
    }
    if (e.target.closest('[data-rp-again]')) { startAudit(); return; }
    const adviceBtn = e.target.closest('[data-rp-advice]');
    if (adviceBtn) {
      const kind = adviceBtn.dataset.rpAdvice; const vars = { x1: ws(), name: TRACK[ui.track].name, items: adviceText(reviews()[rpIdx], kind) };
      if (kind === 'fix') sendToChat(tr('[MAUS Studio {name}: changes]\nProject: {x1}\n{items}\nCheck each item against the current code first. List what you would change or remove and what must keep working, and let me confirm before you start.', vars), tr('changes'));
      else sendToChat(tr('[MAUS Studio {name}: research]\nProject: {x1}\n{items}\nFind this out before changing any code: try or read the real thing, compare on the same task, give links, and stop once more reading would not change the decision. Then tell me what you would do.', vars), tr('research'));
      return;
    }
    const outLink = e.target.closest('[data-rp-url]');
    if (outLink) { actions.openExternalUrl(outLink.dataset.rpUrl); return; }
    if (e.target.closest('#rp-fix')) {
      const r = reviews()[rpIdx];
      sendToChat(tr('[MAUS Studio review gaps]\nProject: {x1}\nType: {name} (round {x3}, {d}, score {s})\nReview summary: {sum}\nList what you would change and let me confirm before you start.', { x1: ws(), name: TRACK[ui.track].name, x3: rpIdx + 1, d: r.d, s: r.s, sum: r.sum }), tr('review gaps'));
    }
  });

  /* ---------------- Overview: projects ---------------- */
  function verifyText(v) {
    if (!v || v.status === 'unknown') return [tr('Never checked'), 'is-idle'];
    if (v.status === 'stale') return [tr('Needs a re-check'), 'is-idle'];
    if (v.status === 'pass') return [tr('Passed'), ''];
    if (v.status === 'ready') return [tr('Ready to commit'), ''];
    return [tr('{failed} failed', { failed: v.failed }), 'is-amber'];
  }
  let citySignature = '';
  function renderProjects() {
    const list = D().saved_projects || [];
    $('#proj-count').textContent = tr('{n} {n|project|projects}', { n: list.length });
    $('#proj-list').innerHTML = list.length ? list.map((p) => {
      const [meta, cls] = p.exists === false ? [tr('Folder not found'), 'is-amber'] : verifyText(p.verify_summary);
      return `<li><button class="proj" type="button" data-proj="${esc(p.workspace_path)}" aria-current="${p.workspace_path === ws()}">
      <span class="sq ${cls}"></span>
      <span class="proj-name">${esc(p.name || baseName(p.workspace_path))}<small>${esc((p.harnesses || []).join(' · '))}</small></span><span class="proj-meta ${cls === 'is-amber' ? 'is-bad' : ''}">${esc(meta)}</span></button></li>`;
    }).join('') : `<li class="status">${tr('No projects yet. Run {x1} in a chat to add the current repository', { x1: esc(shortcut('-onboarding', 'maus')) })}</li>`;
    const pr = project();
    $('#upgrade').hidden = !(pr.loaded && pr.old_layout);
    if (pr.modules?.includes('structure')) {
      const signature = JSON.stringify([ws(),pr.structure]);
      if (citySignature !== signature) {
        citySignature = signature;
        $('#city-card').innerHTML = citySummary(pr.structure, true);
      }
    }
    if (openModalEl === MODALS.city) {
      if (city.workspace !== ws() || (!pr.modules?.includes('structure') && !pr.prompt_audit_enabled)) closeModal(true);
      else {
        city.syncTabs();
        city.update(pr.structure);
      }
    }
    const sel = $('#ws-select');
    const opts = list.map((x) => `<option value="${esc(x.workspace_path)}">${esc(x.name || baseName(x.workspace_path))}</option>`);
    if (ws() && !list.some((x) => x.workspace_path === ws())) opts.unshift(`<option value="${esc(ws())}">${esc(baseName(ws()))}</option>`);
    sel.innerHTML = opts.join('') || ('<option value="">' + tr('No project selected') + '</option>');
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
          parts.push(tr('<strong>{x2}%</strong> of the last {total_commits} commits rolled back ({revert_count} reverted / {fixup_count} reworked)', { total_commits: rm.total_commits, x2: Math.round(rm.rollback_rate * 100), revert_count: rm.revert_count || 0, fixup_count: rm.fixup_count || 0 }));
        }
        if (hasOpenImp) parts.push(tr('To retest: <strong>{open_count}</strong>', { open_count: imp.open_count }));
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
      ? tr('{x1}% rolled back ({revert_count} reverted / {fixup_count} reworked, last {total_commits} non-merge commits)', { x1: (Number(rm.rollback_rate || 0) * 100).toFixed(1), revert_count: rm.revert_count || 0, fixup_count: rm.fixup_count || 0, total_commits: rm.total_commits || 0 })
      : tr('No non-merge commits to count in this repository yet');
    const evRows = (rm.recent_events || []).map((ev) => (
      `<li><span class="sev ${ev.kind === 'revert' ? 'must' : ''}">${esc(ev.kind === 'revert' ? tr('Reverted') : tr('Reworked'))}</span><span class="mono">${esc(ev.short || '')}</span><span>${esc(ev.subject || '')}</span></li>`
    )).join('');
    const impItems = imp.items || [];
    const impRows = impItems.length
      ? impItems.map((it) => `<li><span class="sev ${it.status === 'open' ? 'must' : ''}">${it.status === 'open' ? tr('Open') : tr('Solved')}</span><span><strong>${esc(it.title)}</strong>${it.blocker ? ` — ${esc(it.blocker)}` : ''}${it.repro ? tr(' (repro: <code>{repro}</code>)', { repro: esc(it.repro) }) : ''}</span></li>`).join('')
      : ('<li class="status">' + tr('Nothing waiting for a stronger model (docs/spec/impossible.md is empty or no limit was hit)') + '</li>');
    box.innerHTML = `
      <div class="plane-head" style="align-items:flex-start;flex-wrap:nowrap">
        <div><h2 id="ql-title">${tr('Quality and retests · {x1}', { x1: esc(projName()) })}</h2><p class="lead">${esc(rbText)}</p></div>
        <button class="icon-btn x-btn" type="button" aria-label="${tr('Close')}" data-close><svg class="ic ic-sm" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>
      </div>
      ${evRows ? `<div class="rp-sec"><small>${tr('Recent reverts and rework')}</small><ul class="rp-list">${evRows}</ul></div>` : ''}
      <div class="rp-sec"><small>${tr('Open problems · {path}', { path: esc(imp.path || 'docs/spec/impossible.md') })}</small><ul class="rp-list">${impRows}</ul></div>
      <div class="modal-acts">${(imp.open_count || 0) > 0 ? ('<button class="chip is-primary" type="button" id="ql-retest">' + tr('Have the assistant retest open items') + '</button>') : ''}</div>`;
  }
  on($('#open-quality'), 'click', (e) => { renderQualityModal(); openModal('quality', e.currentTarget); });
  on($('#city-tabs'), 'click', (e) => {
    const b = e.target.closest('[data-city-tab]');
    if (b) city.setTab(b.dataset.cityTab);
  });
  on(rootEl, 'click', (e) => {
    if (!e.target.closest('#ql-retest')) return;
    const imp = project().impossible_tasks || {};
    const names = (imp.items || []).filter((x) => x.status === 'open').map((x) => `- ${x.title}`).join('\n');
    sendToChat(tr('[MAUS retest open problems]\nProject: {x1}\nRead {path} and retest each of the open tasks below. For the ones that pass, change status to retested-pass:\n{names}', { x1: ws(), path: imp.path || 'docs/spec/impossible.md', names }), tr('retest open problems'));
  });
  on(rootEl, 'click', (e) => {
    const b = e.target.closest('[data-proj]'); if (!b) return;
    if (b.dataset.proj !== ws()) actions.selectProject(b.dataset.proj);
  });
  on($('#ws-select'), 'change', (e) => { if (e.target.value && e.target.value !== ws()) actions.selectProject(e.target.value); });
  on($('#upgrade-go'), 'click', () => sendToChat(tr('{x1} Please move the project “{x2}” from its old config to .maus/policy.json (run maus-gate migrate --dry-run first and show me the result; go ahead only after I confirm).', { x1: shortcut('-upgrade'), x2: ws() }), tr('upgrade request')));

  /* ---------------- Overview: handover ---------------- */
  const handover = () => project().handover || {};
  const MARK = {
    ok: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    bad: '<path d="M7 7l10 10M17 7 7 17"/>',
    gap: '<path d="M6 12h12"/>',
  };
  const evRow = (kind, text, meta = '') => `<li class="is-${kind}"><svg class="ic ic-sm" viewBox="0 0 24 24" aria-hidden="true">${MARK[kind]}</svg><span>${esc(text)}</span><em>${meta}</em></li>`;
  const evCol = (title, rows) => (rows.length ? `<div><h3>${title}</h3><ul class="ev">${rows.join('')}</ul></div>` : '');
  function renderHandover() {
    const v = project().verify_summary || {}; const h = handover();
    const checks = v.checks || []; const stale = v.status === 'stale';
    const when = v.updated_at ? ago(v.updated_at) : '';
    const [title, sq, act, primary] = {
      pass: [tr('All checks passed'), '', tr('Check again'), false],
      ready: [tr('Ready to commit'), '', tr('Check again'), false],
      fail: [tr('{failed} {failed|check|checks} failed', { failed: v.failed }), 'is-amber', tr('Have the assistant fix the {failed}', { failed: v.failed }), true],
      stale: [tr('Changed since the last check'), 'is-idle', tr('Check again'), true],
    }[v.status] || [tr('Not checked yet'), 'is-idle', tr('Run checks'), true];
    const meta = v.status === 'unknown' ? tr(v.top_failure)
      : stale ? [when && tr('Last check: {when}', { when }), v.changed?.length ? tr('Changed: {files}', { files: fileList(v.changed, v.changed.length) }) : h.commits_since && tr('{commits_since} {commits_since|commit|commits} since', { commits_since: h.commits_since })].filter(Boolean).join(' · ')
        : [when && tr('Checked {when}', { when }), v.status === 'ready' && tr('{n} {n|file|files} not committed yet', { n: v.uncommitted })].filter(Boolean).join(' · ');
    const done = checks.filter((c) => c.ok !== null).sort((a, b) => a.ok - b.ok)
      .map((c) => evRow(c.ok ? 'ok' : 'bad', tr(c.name), `${stale ? tr('then: ') : ''}${c.ok ? tr('Passed') : tr('Failed')}`));
    const gaps = [...checks.filter((c) => c.ok === null).map((c) => tr(c.name)), ...(h.not_tried || [])].map((x) => evRow('gap', x));
    const cols = checks.length
      ? evCol(stale ? tr('Checked last time') : tr('Checked'), done) + evCol(tr('Not tried yet'), gaps)
      : evCol(tr('To check'), (h.done_when || []).map((x) => evRow('gap', x)));
    $('#handover').innerHTML = `<div class="ho-top"><div>${h.goal ? `<p class="ho-goal">${tr('This work: {goal}', { goal: esc(h.goal) })}</p>` : ''}
      <h2 class="ho-verdict" id="ho-h"><span class="sq ${sq}"></span>${title}</h2>${meta ? `<p class="ho-meta">${esc(meta)}</p>` : ''}</div>
      <button class="chip ${primary ? 'is-primary' : ''}" type="button" id="ho-act">${act}</button></div>
      ${cols ? `<div class="ho-cols ${stale ? 'is-stale' : ''}">${cols}</div>` : ''}`;
  }
  on(rootEl, 'click', (e) => {
    if (!e.target.closest('#ho-act')) return;
    const v = project().verify_summary || {};
    if (v.status !== 'fail') { sendToChat(tr('[MAUS check again]\nProject: {x1}\nRun maus-gate verify on the current code and tell me what passed, what failed and what has not been tried.', { x1: ws() }), tr('check request')); return; }
    const names = (v.checks || []).filter((c) => c.ok === false).map((c) => `- ${tr(c.name)}`).join('\n');
    sendToChat(tr('[MAUS checks failed]\nProject: {x1}\nFailed:\n{names}\nRun them again, find the cause, and tell me how you plan to fix it first.', { x1: ws(), names }), tr('fix request'));
  });

  /* ---------------- Overview: issues ---------------- */
  const sentKey = (kind, list) => `${kind}|${ws()}|${JSON.stringify(list)}`;
  const issues = () => handover().issues || [];
  let issuesFor = '';
  function renderIssues() {
    const list = issues(); const sent = ui.sent.has(sentKey('issues', list));
    $('#iss-count').textContent = tr('{n}@@count', { n: list.length });
    const btn = $('#iss-send'); btn.disabled = sent;
    btn.textContent = sent ? tr('Sent to the assistant') : list.length > 1 ? tr('Send all {n} to the assistant', { n: list.length }) : tr('Send to the assistant');
    const sig = `${sentKey('issues', list)}|${project().verify_summary?.updated_at || ''}`;
    if (sig === issuesFor) return;
    issuesFor = sig;
    $('#iss-list').innerHTML = list.map((it, i) => `<li><button type="button" data-iss="${i}"><span class="n">${i + 1}</span><span>${esc(it.text)}</span><em class="${it.must ? 'is-must' : ''}">${it.must ? tr('Must fix') : tr('Suggestion')}</em></button></li>`).join('');
    const shots = [...new Set(list.map((it) => it.shot).filter(Boolean))];
    const box = $('#iss-shots'); box.hidden = !shots.length; box.innerHTML = '';
    const wsNow = ws();
    shots.forEach((path) => {
      const fig = document.createElement('div'); fig.className = 'shot'; box.appendChild(fig);
      actions.readShot(path).then((url) => {
        if (ws() !== wsNow || !fig.isConnected) return;
        if (!url) { fig.remove(); box.hidden = !box.children.length; return; }
        const im = document.createElement('img'); im.alt = '';
        im.onload = () => fig.style.setProperty('--ar', im.naturalWidth / im.naturalHeight);
        im.src = url; fig.appendChild(im);
        list.forEach((it, i) => {
          if (it.shot !== path) return;
          const pin = document.createElement('button');
          pin.type = 'button'; pin.className = 'iss-pin'; pin.dataset.iss = i; pin.textContent = i + 1;
          pin.setAttribute('aria-label', tr('Issue {x1}: {text}', { x1: i + 1, text: it.text }));
          pin.style.left = `${it.x_pct}%`; pin.style.top = `${it.y_pct}%`;
          fig.appendChild(pin);
        });
      });
    });
  }
  on(rootEl, 'click', async (e) => {
    const hit = e.target.closest('[data-iss]');
    if (hit) { $$('[data-iss]').forEach((el) => el.classList.toggle('is-on', el.dataset.iss === hit.dataset.iss)); return; }
    if (!e.target.closest('#iss-send')) return;
    const list = issues(); const key = sentKey('issues', list);
    const lines = list.map((it, i) => `${i + 1}. [${it.must ? tr('Must fix') : tr('Suggestion')}] ${it.text}${it.shot ? tr(' ({shot}, at {x_pct}%, {y_pct}%)', { shot: it.shot, x_pct: it.x_pct, y_pct: it.y_pct }) : ''}`);
    if (await reallySent(tr('[MAUS interface issues]\nProject: {x1}\nPlease fix the issues below, take new screenshots afterwards, and update artifacts/handover.json:\n{x2}', { x1: ws(), x2: lines.join('\n') }), tr('issue list'))) { ui.sent.add(key); renderIssues(); }
  });

  /* ---------------- Overview: pending ---------------- */
  const habitKind = (trigger) => (trigger === 'ui' ? 'fe' : 'eng');
  function todos() {
    const out = [];
    const r = readyDrafts();
    if (r.length) out.push({ id: 'ready', icon: 'send', title: tr('{n} {n|design|designs} approved', { n: r.length }), sub: tr('Waiting for you to send to build'), yes: tr('Send to build'), no: tr('View') });
    const live = D().live_session || {};
    if (live.workspace_path && !live.is_registered && !ui.skipTodos.has(`live:${live.workspace_path}`)) {
      out.push({ id: `live:${live.workspace_path}`, icon: 'plus', title: live.name || baseName(live.workspace_path), sub: tr('In a chat now, not in Studio yet'), yes: tr('Add'), no: tr('Later') });
    }
    return out;
  }
  const decisions = () => { const l = handover().decisions || []; return ui.sent.has(sentKey('dec', l)) ? [] : l; };
  const pickOf = (d) => ui.picked[`${ws()}|${d.question}`] ?? d.recommended;
  function renderDecisions() {
    const list = decisions();
    $('#dec-list').hidden = $('#dec-send').hidden = !list.length;
    $('#dec-send').disabled = list.some((d) => !pickOf(d));
    $('#dec-list').innerHTML = list.map((d, i) => `<li><strong id="dec-${i}">${esc(d.question)}</strong><div class="opts" role="group" aria-labelledby="dec-${i}">${d.options.map((o, j) => `<button class="chip" type="button" data-dec="${i}" data-opt="${j}" aria-pressed="${pickOf(d) === o}">${esc(o)}${o === d.recommended ? ('<small>' + tr('Recommended') + '</small>') : ''}</button>`).join('')}</div></li>`).join('');
  }
  const pendingCount = () => decisions().length + todos().length + (drafts().length ? 1 : 0);
  on($('#dec-list'), 'click', (e) => {
    const b = e.target.closest('[data-opt]'); if (!b) return;
    const d = decisions()[+b.dataset.dec]; if (!d) return;
    ui.picked[`${ws()}|${d.question}`] = d.options[+b.dataset.opt];
    renderDecisions();
    $(`[data-dec="${b.dataset.dec}"][data-opt="${b.dataset.opt}"]`)?.focus();
  });
  on($('#dec-send'), 'click', async () => {
    const list = decisions(); const key = sentKey('dec', list);
    const lines = list.map((d, i) => `${i + 1}. ${d.question} → ${pickOf(d)}`);
    if (await reallySent(tr('[MAUS my decisions]\nProject: {x1}\n{x2}\nPlease follow these, record them in docs/spec/decisions.md, and remove the settled ones from artifacts/handover.json.', { x1: ws(), x2: lines.join('\n') }), tr('decision'))) { ui.sent.add(key); renderTodos(); layout(true); }
  });
  function renderTodos() {
    const list = todos();
    renderDecisions();
    $('#pend-count').textContent = tr('{v} {v|item|items}', { v: pendingCount() });
    $('#todo-list').innerHTML = list.map((t) => `<li class="todo" data-todo="${esc(t.id)}"><div class="todo-in"><div class="todo-row">
      <span class="todo-ico">${ICON[t.icon]}</span>
      <div class="todo-text"><strong>${esc(t.title)}</strong><span>${esc(t.sub)}</span>
      <div class="todo-acts"><button class="chip is-primary" type="button" data-resolve="${esc(t.id)}" data-yes="1">${t.yes}</button><button class="chip is-ghost" type="button" data-resolve="${esc(t.id)}">${t.no}</button></div></div></div></div></li>`).join('');
  }
  on(rootEl, 'click', async (e) => {
    const b = e.target.closest('[data-resolve]'); if (!b) return;
    const id = b.dataset.resolve; const yes = !!b.dataset.yes;
    if (id === 'ready') { if (yes) sendReady(readyDrafts()); else { boxTab = 'ready'; renderReady(); openModal('ready', b); } return; }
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
    const ml = $('#m-learn'); if (ml) ml.textContent = reframe().on ? tr('On') : tr('Off');
    const mt = $('#m-tools'); if (mt) mt.textContent = tr('{n}@@tools', { n: connectedTools().length });
    const mh = $('#m-habit-n'); if (mh) mh.textContent = tr('{n}@@count', { n: activeHabitCount() });
    const mp = $('#m-packs'); if (mp) mp.textContent = tr('{n} {n|style|styles}', { n: packs().length });
  }

  /* ---------------- Overview: packing layout + FLIP ---------------- */
  const MOD_EL = Object.fromEntries($$('[data-mod]').map((el) => [el.dataset.mod, el]));
  function present() {
    return { handover: Boolean(project().loaded), pending: pendingCount() > 0, issues: issues().length > 0, city: project().modules?.includes('structure'), chart: anyReviews(), projects: true, backup: true };
  }
  function plan() {
    const has = present();
    if (mqNarrow.matches) {
      const order = ['handover', 'pending', 'issues', 'city', 'chart', 'projects', 'backup'].filter((m) => has[m]);
      return { cols: 1, items: order.map((m) => [m, 1]) };
    }
    const wide = !mqMid.matches;
    const cols = wide ? 12 : 6;
    const pref = wide ? { handover: 8, pending: 4, issues: 8, city: 4, chart: 8, projects: 4, backup: has.chart ? 12 : 8 } : { handover: 6, pending: 6, issues: 6, city: 6, chart: 6, projects: 3, backup: 3 };
    const order = ['handover', 'pending', 'issues', 'city', 'chart', 'projects', 'backup'].filter((m) => has[m]);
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
  const sourceLabel = (p) => (p.source === 'personal' ? tr('Personal') : tr('Built-in'));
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
    if (!list.length) { box.innerHTML = `<p class="status">${tr('No styles yet. Run {x1} in a chat to make one from a URL or screenshot', { x1: esc(shortcut('-new-style', 'maus')) })}</p>`; return; }
    box.innerHTML = list.map((p) => {
      const key = packKeyOf(p); const sel = ui.picks.includes(key);
      const sw = packSwatches(p, root.dataset.theme);
      return `<article class="sc" data-sid="${esc(key)}">
        <div class="sc-art" aria-hidden="true"><span class="sc-tag">${esc(cardTag(p))}</span><span class="sc-name">${esc(p.name || p.id)}</span></div>
        <span class="sc-glow" style="--glow:${sw[2]}73"></span>
        <button class="sc-open" type="button" data-detail="${esc(key)}" aria-label="${tr('Full details of “{name}”', { name: esc(p.name || p.id) })}" aria-haspopup="dialog" aria-controls="m-style"></button>
        ${sel ? `<span class="sc-check" aria-hidden="true">${ICON.check}</span>` : ''}
        <div class="sc-detail"><strong>${esc(p.name || p.id)}</strong><p>${esc(p.plain_summary || '')}</p>
          <div class="row"><span class="sws">${sw.map((c) => `<i style="background:${c}"></i>`).join('')}</span>
          <span class="acts"><button class="chip is-ghost" type="button" data-detail="${esc(key)}" aria-haspopup="dialog" aria-controls="m-style">${tr('Details')}</button>
          <button class="chip ${sel ? '' : 'is-primary'}" type="button" data-pick="${esc(key)}">${sel ? tr('Remove') : tr('Pick')}</button></span></div>
        </div></article>`;
    }).join('');
    list.forEach((p) => {
      const art = $(`.sc[data-sid="${q(packKeyOf(p))}"] .sc-art`);
      if (art) art.prepend(thumbNode(p, { theme: root.dataset.theme }));
    });
  }
  function swOf(key) { const p = packBy(key); return p ? packSwatches(p, root.dataset.theme) : ['#ccc', '#333', '#4f54e0']; }
  function chipHTML(key, waiting) {
    return `<span class="t-chip" data-chip="${esc(key)}"><span class="sw">${swOf(key).map((c) => `<i class="${waiting ? 'is-wait' : ''}" style="background:${c}"></i>`).join('')}</span><span class="nm">${esc(packName(key))}</span><button type="button" aria-label="${tr('Remove {key}', { key: esc(packName(key)) })}" data-unpick="${esc(key)}">${ICON.x}</button></span>`;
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
    btn.textContent = sel ? tr('Remove') : tr('Pick'); btn.classList.toggle('is-primary', !sel);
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
    $('#sd-fit').textContent = joinClauses(notFor); $('#sd-fit-b').hidden = !notFor.length;
    $('#sd-why').textContent = p.color_rationale || ''; $('#sd-why-b').hidden = !p.color_rationale;
    syncDetailBtn();
    return true;
  }
  function syncDetailBtn() {
    const sel = ui.picks.includes(detailId); const b = $('#sd-pick');
    b.textContent = sel ? tr('Remove from picks') : tr('Add to picks'); b.classList.toggle('is-primary', !sel);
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
    st.innerHTML = `${pvHTML(pg.kind)}<div class="cap"><b>${esc(pg.name)}</b><span>${tr('{x1} page', { x1: PAGE_KINDS[pg.kind] || PAGE_KINDS.generic })}</span><button class="chip replay" type="button" data-replay aria-label="${tr('Replay the {name} sample', { name: esc(pg.name) })}">${tr('Replay')}</button></div>`;
    if (!play) st.querySelectorAll('.pv i').forEach((i) => { i.style.animationDelay = '-10s'; });
  }
  const VP_NAME = { desktop: tr('Desktop'), mobile: tr('Mobile'), both: tr('Both') };
  function renderPages() {
    const list = pagesOf();
    $('#pages').innerHTML = list.map((pg) => `<button class="pg-chip${pg.id === stagePage ? ' is-show' : ''}" type="button" data-page="${esc(pg.id)}" aria-pressed="${prep.pages.includes(pg.id)}"><span class="bx" aria-hidden="true">${CK}</span>${esc(pg.name)}<small>${PAGE_KINDS[pg.kind] || PAGE_KINDS.generic}</small></button>`).join('');
    $('#pages-src').textContent = list.length ? tr('Page names come from drafts on the canvas; you can add your own') : tr('No pages yet. Add one first');
    $('#pg1-sum').textContent = tr('{n} {n|page|pages} · {x2}', { n: prep.pages.length, x2: VP_NAME[prep.vp] });
  }
  function segBtns(items, cur, attr, dis) {
    return items.map(([v, t]) => `<button type="button" ${attr}="${esc(v)}" aria-pressed="${v === cur}"${dis && dis(v) ? ' class="is-dis"' : ''}>${esc(t)}</button>`).join('');
  }
  function renderSlots() {
    const p = ui.picks;
    $('#slots').innerHTML = prep.slots.map((sl, i) => {
      const modeSeg = `<div class="seg slide" role="group" aria-label="${tr('How version {x1} is composed', { x1: i + 1 })}" style="--n:2"><span class="seg-thumb" aria-hidden="true"></span>
        <button type="button" data-sm="single" data-slot="${i}" aria-pressed="${sl.mode === 'single'}">${tr('One style')}</button>
        <button type="button" data-sm="blend" data-slot="${i}" aria-pressed="${sl.mode === 'blend'}" data-tip="${p.length < 2 ? tr('Blend|Pick at least two styles to blend') : tr('Blend|Combine several styles in one version: find a shared base first, then decide where each one is used')}">${tr('Blend')}</button></div>`;
      const stys = p.map((key) => `<button class="sty" type="button" data-ss="${esc(key)}" data-slot="${i}" aria-pressed="${sl.styles.includes(key)}">${thumb(key)}${esc(packName(key))}</button>`).join('');
      let body = `<div class="stys" role="group" aria-label="${tr('Styles for version {x1}', { x1: i + 1 })}">${stys}</div>`;
      if (sl.mode === 'blend') {
        const keys = sl.assign === 'layer' ? LAYERS : prep.pages.map((id) => [id, pageName(id)]);
        const rows = keys.map(([k, t]) => `<div class="blend-row"><span>${esc(t)}</span><div class="seg" role="group" aria-label="${tr('{t} from', { t: esc(t) })}">${sl.styles.map((key) => `<button type="button" data-bm="${esc(k)}" data-slot="${i}" data-v="${esc(key)}" aria-pressed="${sl.map[k] === key}">${esc(packName(key))}</button>`).join('')}</div></div>`).join('');
        body += `<div class="blend">
          <div class="blend-row"><span>${tr('Split')}</span><div class="seg" role="group" aria-label="${tr('How styles are assigned')}">${segBtns([['layer', tr('By layer')], ['page', tr('By page')]], sl.assign, `data-slot="${i}" data-ba`, (v) => v === 'page' && prep.pages.length < 2)}</div></div>
          ${rows}
          <dl class="harm"><dt>${tr('Unify first')}</dt><dd>${tr('Type scale, spacing, corner radii, color roles, component shapes, motion curves')}</dd><dt>${tr('Keep different')}</dt><dd>${sl.assign === 'layer' ? tr('Only the chosen layers differ; the rest follows the shared base') : tr('Main visual, illustration, accent color, section mood. Pages change, the product does not')}</dd></dl>
        </div>`;
      }
      return `<li class="slot"><div class="slot-head">${tr('<b>Version {x1}</b>{modeSeg}', { x1: i + 1, modeSeg })}</div>${body}</li>`;
    }).join('');
    fillThumbs($('#slots'));
    const singles = prep.slots.filter((x) => x.mode === 'single').length;
    $('#pg2-sum').textContent = tr('{n} {n|version|versions} · one style {singles} · blend {x3}', { n: prep.slots.length, singles, x3: prep.slots.length - singles });
  }
  function mayaCopy(v) {
    const c = 100 - v;
    if (v <= 10) return tr('<b>Almost a copy of the category norm</b>, only reskinned. Safest, and the easiest to confuse with other products.');
    if (v <= 25) return tr('<b>Familiar structure, one deliberate break</b>: memorable, with nothing new to learn. Most products stop here.');
    if (v <= 45) return tr('<b>Clearly new layout or interaction</b>, with the main action still obvious at a glance.');
    if (v === 50) return tr('<b>Half norm, half new</b>: often pleases neither side. Better to lean one way.');
    return `<span class="flag">${tr('Inverted')}</span>${tr('<b>{v}% new outweighs {c}% norm</b>: you are asking for surprise. This level produces a <b>concept</b>. It may drift from your back end and data, so it suits ideas rather than direct development. The canvas labels it “Concept”.', { v, c })}`;
  }
  function renderMaya() {
    const v = prep.maya; const el = $('#maya');
    el.value = v; el.style.setProperty('--p', `${v}%`);
    el.closest('.maya').classList.toggle('is-flip', v > 50);
    el.setAttribute('aria-valuetext', tr('Norm {x1}, new {v}', { x1: 100 - v, v }));
    $('#maya-val').textContent = tr('Norm {x1} · New {v}', { x1: 100 - v, v });
    $('#maya-desc').innerHTML = mayaCopy(v);
  }
  const axVal = (j, v) => (v === 0 ? tr('Center') : `${v < 0 ? AXES[j][3] : AXES[j][4]}${Math.abs(v) === 2 ? tr(' (strong)') : ''}`);
  function renderAxes() {
    $('#axes-sum').textContent = prep.axesTouched ? tr('Adjusted by hand') : tr('All centered');
    $('#axes').innerHTML = AXES.map(([, t, en, a, b], j) => `<div class="axis"><span class="nm"><strong>${t}</strong><small>${en}</small></span>
      <span class="ex">${axisPv(j, 0)}${a}</span>
      <span class="rg"><input type="range" min="-2" max="2" step="1" value="${prep.axes[j]}" data-axis="${j}" aria-label="${tr('{t}: {a} to {b}', { t, a, b })}" aria-valuetext="${axVal(j, prep.axes[j])}"><span class="vv" id="axv-${j}">${axVal(j, prep.axes[j])}</span></span>
      <span class="ex">${axisPv(j, 1)}${b}</span></div>`).join('')
      + (prep.axesTouched ? ('<p class="axes-note"><button type="button" data-axes-reset>' + tr('Center all') + '</button></p>') : '');
  }
  function avRow(id, t, sub, sel, kind) {
    return `<li class="av${sel ? '' : ' is-off'}"><button class="ck" type="button" role="checkbox" aria-checked="${sel}" data-av="${kind}" data-id="${esc(id)}" aria-label="${esc(t)}">${CK}</button><span class="t">${esc(t)}</span>${sub}</li>`;
  }
  const prefList = () => feHabits().map((h) => ({ id: h.id, t: h.text, src: tr('Front-end habit · {h}', { h: scopeLabel(h) }) }));
  function renderAvoid() {
    $('#av-base-n').textContent = tr('{v} {v|item|items}', { v: AV_BASE.length });
    $('#av-base').innerHTML = AV_BASE.map((t) => `<li class="av"><span class="dot" aria-hidden="true">${CK}</span><span class="t">${t}</span></li>`).join('');
    const prefs = prefList();
    $('#av-prefs').innerHTML = prefs.length ? prefs.map((r) => avRow(r.id, r.t, `<span class="src">${esc(r.src)}</span>`, !!prep.prefs[r.id], 'prefs')).join('')
      : ('<li class="av is-off"><span class="t">' + tr('No active front-end habits yet') + '</span></li>');
    const pOn = prefs.filter((r) => prep.prefs[r.id]).length;
    $('#pg6-sum').textContent = tr('Baseline {n} · Habits {pOn}/{n2}', { n: AV_BASE.length, pOn, n2: prefs.length });
  }
  function briefText() {
    const L = [];
    L.push(tr('[MAUS Studio design brief]'));
    L.push(tr('Project: {x1}', { x1: ws() }));
    L.push(tr('Pages: {x1} · Viewport: {x2} · use the project’s real copy', { x1: joinList(prep.pages.map(pageName)) || tr('(none selected)'), x2: { desktop: tr('Desktop 1440'), mobile: tr('Mobile 390'), both: tr('Desktop 1440 + mobile 390') }[prep.vp] }));
    const ref = (key) => { const p = packBy(key); return p ? tr('{name} (style pack {source}/{id})', { name: p.name, source: p.source || 'builtin', id: p.id }) : key; };
    L.push('', tr('## Make {x1} {x1|version|versions}', { x1: drawN() }));
    prep.slots.forEach((sl, i) => {
      if (sl.mode === 'single') L.push(tr('{x1}. One style: {x2}', { x1: i + 1, x2: ref(sl.styles[0]) }));
      else {
        const keys = sl.assign === 'layer' ? LAYERS : prep.pages.map((id) => [id, pageName(id)]);
        L.push(tr('{x1}. Blend (by {x2}): {x3}', { x1: i + 1, x2: sl.assign === 'layer' ? tr('layer') : tr('page'), x3: joinList(keys.map(([k, t]) => `${t}←${packName(sl.map[k])}`)) }));
        L.push(`   ${tr('Style packs used: {x1}', { x1: joinList(sl.styles.map(ref)) })}`);
        L.push(('   ' + tr('Reconcile first: take one shared base from these styles (type scale, spacing, corner radii, color roles, component shapes, motion curves) and show the reconciliation table before designing. It must not look like several products stitched together')));
      }
    });
    L.push('', tr('## Novelty (MAYA): norm {x1} / new {maya}{x3}', { x1: 100 - prep.maya, maya: prep.maya, x3: prep.maya > 50 ? (' ' + tr('(inverted: treat it as a concept and set concept to true in push_canvas_draft)')) : '' }));
    if (prep.axesTouched) L.push(tr('## Visual tone: {x1}', { x1: AXES.map(([, t], j) => `${t}${axVal(j, prep.axes[j])}`).join(' · ') }));
    L.push(tr('## Motion: {x1}', { x1: { low: tr('almost none, fades only'), mid: tr('moderate, transitions for state and page changes'), high: tr('rich, choreographed entrances, scroll storytelling, pick-up feedback') }[prep.motion] }));
    if (prep.motionNote) L.push(`   ${tr('Details: {motionNote}', { motionNote: prep.motionNote })}`);
    L.push('', tr('## Avoid'));
    L.push(tr('Quality baseline: {x1}', { x1: joinClauses(AV_BASE) }));
    prefList().filter((r) => prep.prefs[r.id]).forEach((r) => L.push(`- ${r.t}`));
    L.push('', tr('## Output: {x1}; {x2}', { x1: prep.fid === 'gray' ? tr('first round in gray wireframes only, color after I choose') : tr('full visuals straight away'), x2: prep.img ? tr('generate images for the main visual') : tr('no generated images; use open assets or leave image slots') }));
    if (prep.note) L.push('', tr('## Notes'), prep.note);
    L.push('', tr('Push each version to the canvas with push_canvas_draft as a draft for review: page takes the page name, slot the version number. Score reviews against this brief.'));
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
    $('#pb-cost').innerHTML = n > 5 ? `${tr('{n} {n|version|versions}', { n })} <span class="w">${tr('More than 5 brings little extra')}</span>` : tr('{n} {n|version|versions}', { n });
    $('#dock-cost').textContent = tr('{n} {n|version|versions} · {n2} {n2|page|pages}', { n, n2: prep.pages.length });
    $('#prep-go').textContent = tr('Start designing'); $('[data-prep-go]').textContent = tr('Start designing');
    $('#pg1-sum').textContent = tr('{n} {n|page|pages} · {x2}', { n: prep.pages.length, x2: VP_NAME[prep.vp] });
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
    $('#prep-proj').textContent = tr('{x1} · {n} {n|style|styles} picked', { x1: projName(), n: ui.picks.length });
    $('#pb-sub').textContent = tr('Sent to the chat as is when you start');
    $('#prep-go').dataset.tip = tr('Start designing|Sends the final brief to the chat; the assistant designs from it and pushes drafts to the canvas');
    $('[data-prep-go]').dataset.tip = $('#prep-go').dataset.tip;
    syncSlides(false);
  }
  function touch(full) { prep.touched = true; $('#tray-go-t').textContent = tr('Back to workshop'); if (full) { reconcilePrep(); renderPages(); renderSlots(); renderAxes(); } renderBrief(); syncSlides(true); }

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
      if (prep.pages.includes(id)) { if (prep.pages.length === 1) { toast(tr('Select at least one page')); return; } prep.pages = prep.pages.filter((x) => x !== id); } else prep.pages.push(id);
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
      if (sm.dataset.sm === 'blend') { if (ui.picks.length < 2) { toast(tr('Pick another style in the gallery first to blend')); return; } if (sl.mode !== 'blend') Object.assign(sl, blendSlot(sl.styles.length >= 2 ? sl.styles : ui.picks.slice(0, 3))); }
      else { sl.mode = 'single'; sl.styles = [sl.styles[0]]; }
      touch(true); return;
    }
    const ss = e.target.closest('[data-ss]');
    if (ss) {
      const sl = prep.slots[+ss.dataset.slot]; const id = ss.dataset.ss;
      if (sl.mode === 'single') sl.styles = [id];
      else if (sl.styles.includes(id)) { if (sl.styles.length <= 2) { toast(tr('A blend needs at least two styles')); return; } sl.styles = sl.styles.filter((x) => x !== id); }
      else sl.styles.push(id);
      touch(true); const again = $(`[data-ss="${q(id)}"][data-slot="${ss.dataset.slot}"]`); if (again) again.focus({ preventScroll: true }); return;
    }
    const ba = e.target.closest('[data-ba]');
    if (ba) { if (ba.dataset.ba === 'page' && prep.pages.length < 2) { toast(tr('Select two or more pages above to split by page')); return; } prep.slots[+ba.dataset.slot].assign = ba.dataset.ba; touch(true); return; }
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
    if (pagesOf().some((p) => p.id === name)) { toast(tr('“{name}” already exists', { name })); return; }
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
    try { await navigator.clipboard.writeText(briefText()); toast(tr('Brief copied')); } catch { openCopy(tr('Copy brief'), briefText()); }
  });
  async function startDraw() { if (await sendToChat(briefText(), tr('final brief for {x1} {x1|version|versions}', { x1: drawN() }))) closePrep('canvas'); }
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
    const slide = (d) => (narrow ? `translateX(${d}px)` : `translateY(${d}px)`);
    root.dataset.prep = 'in';
    prepEl.hidden = false; prepEl.inert = false; prepEl.scrollTop = 0;
    $('.app').inert = true;
    const done = () => { if (seq !== prepSeq) return; root.dataset.prep = 'on'; prepRun.forEach((a) => a.cancel()); prepRun = []; trayWrap.hidden = true; $('#prep-h').focus({ preventScroll: true }); };
    if (still()) {
      prepRun.push($('.app').animate([{ opacity: 1 }, { opacity: 0 }], { duration: 160, fill: 'forwards' }));
      prepRun.push(prepEl.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 180 }));
      prepRun[0].finished.then(done).catch(ignoreAbort); return;
    }
    const outs = appUnits().map((el, i) => { const k = Math.min(i, 6); return el.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: slide(-(28 + k * 6)) }], { duration: 140 + k * 12, delay: k * 10, easing: EASE_IN_QUINT, fill: 'forwards' }); });
    outs.push(trayWrap.animate([{ transform: 'translate(-50%, 0)', opacity: 1 }, { transform: 'translate(-50%, 130%)', opacity: 0 }], { duration: 220, easing: EASE_IN_QUINT, fill: 'forwards' }));
    outs.push($('.app').animate([{ opacity: 1 }, { opacity: 0 }], { duration: 220, easing: EASE_IN_QUINT, fill: 'forwards' }));
    prepRun.push(...outs);
    prepRun.push($('.prep-bg').animate([{ opacity: 0 }, { opacity: 1 }], { duration: 360, delay: 40, easing: 'ease-out', fill: 'backwards' }));
    prepUnits().forEach((el, i) => { const k = Math.min(i, 8); prepRun.push(el.animate([{ opacity: 0, transform: slide(44 + k * 5) }, { opacity: 1, transform: 'none' }], { duration: 440 + k * 16, delay: 50 + k * 24, easing: EASE_OUT_EXPO, fill: 'backwards' })); });
    Promise.all(prepRun.map((a) => a.finished)).then(done).catch(ignoreAbort);
  }
  function closePrep(to) {
    if (!root.dataset.prep) return;
    const seq = ++prepSeq; prepRun.forEach((a) => a.cancel()); prepRun = [];
    const narrow = mqNarrow.matches;
    const slide = (d) => (narrow ? `translateX(${d}px)` : `translateY(${d}px)`);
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
    units.forEach((el, i) => { const k = Math.min(i, 6); prepRun.push(el.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: slide(28 + k * 6) }], { duration: 140 + k * 12, delay: k * 10, easing: EASE_IN_QUINT, fill: 'forwards' })); });
    prepRun.push(prepEl.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 220, easing: EASE_IN_QUINT, fill: 'forwards' }));
    prepRun.push(app.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, delay: 40, easing: 'ease-out', fill: 'backwards' }));
    appUnits().forEach((el, i) => { const k = Math.min(i, 8); prepRun.push(el.animate([{ opacity: 0, transform: slide(-(40 + k * 4)) }, { opacity: 1, transform: 'none' }], { duration: 420 + k * 14, delay: 50 + k * 24, easing: EASE_OUT_EXPO, fill: 'backwards' })); });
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
      const label = a.note || tr('No comment yet');
      return `${box}<button class="ann-mark${a.type === 'box' ? ' is-box' : ''}${open}" type="button" data-ann="${esc(a.id)}" style="left:${a.x}%;top:${a.y}%" aria-label="${tr('Note {x1}: {label}', { x1: i + 1, label: esc(label) })}" title="${esc(label)}">${i + 1}</button>`;
    }).join('');
  }
  function pendingGroups() {
    return drafts().map((d) => ({ d, list: annsOf(d.id).filter((a) => !a.sent) })).filter((x) => x.list.length);
  }
  function renderBasket() {
    const b = pendingGroups(); const n = b.reduce((a, x) => a + x.list.length, 0);
    $('#basket-sum').textContent = b.length > 1 ? tr('{n} {n|note|notes} · {n2} pages', { n, n2: b.length }) : tr('{n}@@count', { n });
    $('#basket-pages').innerHTML = b.length > 1 ? b.map((x) => `<li><span>${esc(x.d.title)}</span><span class="num">${x.list.length}</span></li>`).join('') : '';
    $('#send-notes').disabled = n === 0;
    $('#send-notes').textContent = n ? tr('Send all to chat ({n})', { n }) : tr('Send all to chat');
    $('#basket-note').textContent = '';
    if (!notesSeen) $('#jump-text').textContent = n ? tr('Notes {n}', { n }) : tr('Notes');
  }
  function renderIdx() {
    const d = curDraft();
    $('#note-count').textContent = tr('{n}@@count', { n: work.length });
    $('#idx').innerHTML = work.length ? work.map((a, i) => `<li><button type="button" class="${a.type === 'box' ? 'is-box' : ''} ${a.id === openId ? 'is-open' : ''}" data-ann="${esc(a.id)}"><b>${i + 1}</b><span>${esc(a.note || tr('(empty)'))}<small>${a.type === 'box' ? tr('Box') : tr('Pin')}</small></span></button></li>`).join('')
      : `<li class="empty-note">${d ? tr('No notes yet') : tr('No drafts to review')}</li>`;
    renderBasket();
  }
  function renderCompareGrid() {
    const grid = $('#compare-grid'); if (!grid) return;
    const list = drafts();
    grid.innerHTML = list.map((d, idx) => {
      const cnt = annsOf(d.id).filter((a) => !a.sent).length;
      return `<article class="cmp-card">
        <div class="cmp-head"><strong>${esc(d.title)}</strong><small class="num">${esc(vpLabel(d.viewport))}${cnt ? ` ${tr('· {cnt} {cnt|note|notes}', { cnt })}` : ''}</small></div>
        <div class="cmp-thumb" data-cmp-thumb="${esc(d.id)}"></div>
        <div class="todo-acts"><button class="chip is-ghost" type="button" data-cmp-focus="${idx}">${tr('Open alone')}</button><button class="chip" type="button" data-cmp-approve="${esc(d.id)}">${tr('Approve')}</button></div>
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
    if (cmpBtn) { cmpBtn.hidden = list.length < 2; cmpBtn.setAttribute('aria-pressed', String(ui.boardCompare)); cmpBtn.textContent = ui.boardCompare ? tr('Back to one page') : tr('Compare ({n})', { n: list.length }); }
    const zoomBtn = $('#board-zoom');
    if (zoomBtn) {
      zoomBtn.hidden = !d || ui.boardCompare;
      zoomBtn.setAttribute('aria-pressed', String(ui.boardZoom === 2));
      zoomBtn.textContent = ui.boardZoom === 2 ? tr('Back to 100%') : tr('Zoom to 200%');
    }
    const isZoomed = Boolean(d && !ui.boardCompare && ui.boardZoom === 2);
    frame.classList.toggle('is-zoom', isZoomed);
    stageEl.classList.toggle('is-zoom', isZoomed);
    const cmpGrid = $('#compare-grid');
    if (cmpGrid) cmpGrid.hidden = !ui.boardCompare || list.length < 2;
    frame.hidden = !d || ui.boardCompare; $('#board-empty').hidden = !!d;
    const pickSel = $('#page-pick');
    pickSel.innerHTML = list.map((x, i) => `<option value="${i}">${esc(x.title)}${x.concept ? tr(' (concept)') : ''}</option>`).join('') || ('<option>' + tr('No drafts to review') + '</option>');
    pickSel.value = String(ui.boardIdx); pickSel.disabled = !d;
    $('#board-vp').textContent = d ? vpLabel(d.viewport) : '';
    $('#board-acts').hidden = !d || ui.boardCompare;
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
    $('#pop-meta').textContent = a.type === 'box' ? tr('Boxed area') : tr('Pin');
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
      if (res.ok) toast(tr('Approved and moved to Ready'));
      renderBoard();
    }
  });
  on($('#send-notes'), 'click', async () => {
    const saving = closePop(false);
    const btn = $('#send-notes'); btn.disabled = true;
    await saving;
    const res = await actions.sendAnnotations();
    if (res.ok) toast(tr('{count} {count|note|notes} sent to the chat', { count: res.count }));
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
    jump.setAttribute('aria-label', notesSeen ? tr('Back to the page') : tr('Jump to notes'));
    if (notesSeen) $('#jump-text').textContent = tr('Back to the page'); else renderBasket();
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
      price: custom ? (t.pricing || tr('Added by you')) : (PRICING[t.pricing] || ''),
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
    const sub = t.connected ? (t.custom ? tr('Added by you') : tr('Detected')) : t.price;
    return `<button class="tile" type="button" data-app="${esc(t.id)}" aria-label="${esc(t.name)}" aria-haspopup="dialog" aria-controls="m-app">${icoHTML(t)}<strong>${esc(t.short)}</strong><small>${esc(sub)}</small></button>`;
  }
  function renderTools() {
    const conn = connectedTools();
    $('#conn-count').textContent = conn.length;
    $('#dock').innerHTML = conn.map(tileHTML).join('') + ('<button class="tile is-add" id="reg-tile" type="button" data-open="tool" aria-haspopup="dialog" aria-controls="m-tool"><span class="app-ico">+</span><strong>' + tr('Add') + '</strong><small>' + tr('Your own tool') + '</small></button>');
    const rest = allTools().filter((t) => !t.connected);
    const cats = Object.keys(TOOL_CATS).filter((k) => k === 'all' || rest.some((t) => t.cat === k));
    if (!cats.includes(ui.cat)) ui.cat = 'all';
    $('#cat-filter').innerHTML = cats.length > 2 ? cats.map((k) => `<button type="button" data-cat="${k}" aria-pressed="${ui.cat === k}">${TOOL_CATS[k]}</button>`).join('') : '';
    const list = rest.filter((t) => ui.cat === 'all' || t.cat === ui.cat);
    $('#cat-grid').innerHTML = list.map(tileHTML).join('') || ('<p class="status">' + tr('Everything is connected') + '</p>');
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
  const X_BTN = ('<button class="icon-btn x-btn" type="button" aria-label="' + tr('Close') + '" data-close><svg class="ic ic-sm" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>');
  function renderDrawer() {
    const t = allTools().find((x) => x.id === drawerId); if (!t) return;
    const r = t.raw;
    const caps = Array.isArray(r.capabilities) ? r.capabilities : [];
    const url = typeof r.official_url === 'string' && /^https:\/\//.test(r.official_url) ? r.official_url : '';
    $('#dr-box').innerHTML = `
      <div class="dr-head">${icoHTML(t)}
        <div style="min-width:0"><h2 id="dr-title">${esc(t.name)}</h2><p class="lead">${esc([TOOL_CATS[t.cat], t.price].filter(Boolean).join(' · '))}</p></div>${X_BTN}</div>
      ${t.desc ? `<div class="dr-sec"><p>${esc(t.desc)}</p></div>` : ''}
      ${caps.length ? `<div class="dr-sec"><small>${tr('Good for')}</small><ul class="dr-list">${caps.map((c) => `<li>${esc(c)}</li>`).join('')}</ul></div>` : ''}
      ${r.pitfall ? `<div class="dr-sec"><small>${tr('Watch out')}</small><p>${esc(r.pitfall)}</p></div>` : ''}
      ${!t.connected && r.install_hint ? `<div class="dr-sec"><small>${tr('How to connect')}</small><p>${esc(r.install_hint)}</p></div>` : ''}
      <div class="modal-acts" style="margin-top:auto">
        ${url ? `<button class="chip is-ghost" type="button" data-url="${esc(url)}">${tr('Website')}</button>` : ''}
        ${t.custom && !t.registry ? `<button class="chip is-ghost" type="button" data-unreg="${esc(t.id)}">${tr('Remove entry')}</button>` : ''}
        ${t.connected ? `<button class="chip is-primary" type="button" data-use="${esc(t.id)}">${tr('Use now')}</button>` : `<button class="chip is-primary" type="button" data-connect="${esc(t.id)}">${tr('Have the assistant connect it')}</button>`}
      </div>`;
  }
  on(rootEl, 'click', async (e) => {
    const a = e.target.closest('[data-app]');
    if (a) { drawerId = a.dataset.app; renderDrawer(); openModal('app', a); return; }
    const c = e.target.closest('[data-cat]');
    if (c) { ui.cat = c.dataset.cat; renderTools(); return; }
    const hit = (attr) => { const b = e.target.closest(`[data-${attr}]`); return b ? allTools().find((x) => x.id === b.dataset[attr.replace(/-./g, (m) => m[1].toUpperCase())]) : null; };
    const k = hit('connect');
    if (k) { closeModal(true); sendToChat(tr('{x1} Please connect {name} ({id}) for me. If it needs a login or key, walk me through authorizing it on this computer. Do not put keys in the repository or the chat.', { x1: shortcut('-tools'), name: k.name, id: k.id }), tr('connection request')); return; }
    const u = hit('use');
    if (u) { closeModal(true); sendToChat(tr('Please use {name} for the current task', { name: u.name }), tr('command')); return; }
    const un = hit('unreg');
    if (un) {
      closeModal(true);
      const rest = (D().custom_tools?.tools || []).filter((x) => x.id !== un.id && !x.registry_file);
      const res = await actions.saveCustomTools(rest);
      if (res.ok) toast(tr('Removed “{name}”', { name: un.name }));
      return;
    }
    const link = e.target.closest('[data-url]');
    if (link) actions.openExternalUrl(link.dataset.url);
  });
  on($('#rescan'), 'click', async () => {
    const before = connectedTools().length;
    await actions.syncStudioState({ silent: true });
    const n = connectedTools().length - before;
    toast(n > 0 ? tr('{n} new {n|tool|tools} detected', { n }) : tr('No new tools found'));
  });
  const reg = { via: 'mcp', jobs: [], auth: false };
  const VIA = { mcp: tr('MCP connector'), cli: tr('Command-line program'), skill: 'Skill', api: tr('Web API'), unknown: tr('Not sure, please find out') };
  function regPrompt() {
    const f = new FormData($('#tool-form'));
    const v = (k) => String(f.get(k) || '').trim();
    const lines = [tr('[MAUS connect a tool] Please use {x1} to connect a tool:', { x1: shortcut('-tools') }), tr('- Display name: {x1}', { x1: v('name') || tr('(not filled in)') }), tr('- Call name: {x1}', { x1: v('id') || tr('(not filled in)') }), tr('- Called through: {x1}', { x1: VIA[reg.via] })];
    if (v('src')) lines.push(tr('- Website or repository: {x1}', { x1: v('src') }));
    if ($('#tool-form .reg-more').open || v('price') || reg.jobs.length) {
      lines.push(tr('- Category: {text}', { text: $('#tool-form [name=cat]').selectedOptions[0].text }));
      if (v('price')) lines.push(tr('- Pricing: {x1}', { x1: v('price') }));
      if (reg.jobs.length) lines.push(tr('- Good for: {x1}', { x1: joinList(reg.jobs) }));
      if (v('cmd')) lines.push(tr('- Shortcut: {x1}', { x1: v('cmd') }));
      if (v('note')) lines.push(tr('- Notes: {x1}', { x1: v('note') }));
    }
    if (reg.auth) lines.push(tr('- Needs a login or key: walk me through authorizing it on this computer. Do not put keys in the repository or the chat'));
    if (v('json')) lines.push('', tr('I have written the config. Validate it before saving:'), '```json', v('json'), '```');
    lines.push('', tr('When it works, add it to the MAUS Studio toolbox.'));
    return lines.join('\n');
  }
  function renderRegJobs() {
    const box = $('#reg-jobs'); const inp = $('#reg-job-in');
    box.querySelectorAll('.tag').forEach((t) => t.remove());
    reg.jobs.forEach((j, i) => inp.insertAdjacentHTML('beforebegin', `<span class="tag"><span>${esc(j)}</span><button type="button" data-job-x="${i}" aria-label="${tr('Delete {j}', { j: esc(j) })}">${ICON.x}</button></span>`));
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
    if (!name.value.trim()) msg = tr('Enter a display name');
    else if (!idv) msg = tr('Enter a call name');
    else if (!/^[a-z0-9-]+$/.test(idv)) msg = tr('Call names can only use lowercase letters, digits and -');
    else if (allTools().some((t) => t.id === idv)) msg = tr('Call name {idv} is already taken', { idv });
    else if (f.elements.json.value.trim()) { try { JSON.parse(f.elements.json.value); } catch { msg = tr('The config is not valid JSON'); } }
    st.textContent = msg; st.classList.toggle('is-err', !!msg);
    if (msg) (!name.value.trim() ? name : msg === tr('The config is not valid JSON') ? f.elements.json : id).focus();
    return !msg;
  }
  on($('#reg-copy'), 'click', async () => {
    if (!regCheck()) return;
    try { await navigator.clipboard.writeText(regPrompt()); toast(tr('Copied')); } catch { openCopy(tr('Copy connection request'), regPrompt()); }
  });
  on($('#tool-form'), 'submit', async (e) => {
    e.preventDefault();
    if (!regCheck()) return;
    const sent = await sendToChat(regPrompt(), tr('connection request'));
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
      $('#tier-pend-t').textContent = tr('To apply: {x1}', { x1: TIER_NAME[req.tier] });
      $('#tier-pend-s').textContent = tr('(now {x1}). Saved in the project’s .maus/requested-tier.json. The assistant will add or remove the matching gates next time it works on this project.', { x1: TIER_NAME[curTier()] });
    }
    const showSealDraft = !!(pr.loaded && pr.sealed && dirty);
    $('#seal-draft').hidden = !showSealDraft;
    if (showSealDraft) {
      $('#seal-draft-t').textContent = pr.seal_missing
        ? tr('This gate was sealed before and its seal is missing. Changes need verification')
        : tr('The gate is sealed. Changes need verification');
      $('#seal-draft-s').textContent = pr.seal_missing
        ? tr('The seal is missing in this workspace, so the prompt below also asks to reseal and verify. Send it to go ahead, or cancel to restore.')
        : tr('The prompt below follows your current level and modules. Send it once it looks right, or cancel to restore.');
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
    if (!pr.loaded) { $('#tier-desc').textContent = tr('Select a project at the top first'); $('#check-fold').hidden = true; $('#tier-seg').hidden = true; return; }
    $('#check-fold').hidden = false; $('#tier-seg').hidden = false;
    const mods = activeSel.modules || [];
    const editable = pr.sealed || (!pr.profile_exists || pr.editable !== false);
    const hasAutoGate = mods.includes('gate') && !(activeSel.manual || []).includes('gate');
    const customNoGate = tier === 'custom' && !hasAutoGate;
    $('#tier-desc').textContent = pr.seal_missing
      ? tr('{x1} · sealed before, seal missing; changes need verification{x2}', { x1: TIER_NAME[tier] || tr(pr.package_label), x2: dirty ? tr(' (preview · not sent)') : '' })
      : pr.sealed
        ? tr('{x1} · gate sealed; changes need verification{x2}', { x1: TIER_NAME[tier] || tr(pr.package_label), x2: dirty ? tr(' (preview · not sent)') : '' })
        : tr('{x1} · {n} on{x3}', { x1: TIER_NAME[tier] || tr(pr.package_label), n: mods.length, x3: customNoGate ? (' ' + tr('· automatic gate off')) : '' });
    const row = (m) => {
      const key = modKey(m);
      const isOn = !!key;
      const lvl = key && key.includes(':') ? key.split(':')[1] : (m.levels ? m.levels[0] : null);
      const canEdit = editable;
      const levels = m.levels && isOn && canEdit
        ? `<span class="seg" role="group" aria-label="${tr('{name} level', { name: m.name })}">${m.levels.map((l, i) => `<button type="button" data-level="${m.id}:${l}" aria-pressed="${l === lvl}">${m.levelNames[i]}</button>`).join('')}</span>`
        : (m.levels && isOn ? `<span class="mod-st">${m.levelNames[m.levels.indexOf(lvl)] || ''}</span>` : '');
      const manual = activeSel.manual?.includes(m.id);
      const trigger = isOn && canEdit ? `<span class="seg" role="group" aria-label="${tr('{name} trigger', { name: m.name })}">
        <button type="button" data-mode="auto" data-id="${m.id}" aria-pressed="${!manual}">${tr('Auto')}</button>
        <button type="button" data-mode="manual" data-id="${m.id}" aria-pressed="${!!manual}">${tr('Manual only')}</button></span>` : '';
      const run = manual && isOn && !req && !dirty ? `<button class="chip" type="button" data-run="${m.id}">${tr('Run')}</button>` : '';
      const ctl = canEdit
        ? `<button class="switch" type="button" role="switch" aria-checked="${isOn}" data-mod-toggle="${m.id}" aria-label="${m.name}"></button>`
        : `<span class="mod-st${isOn ? ' is-on' : ''}">${isOn ? tr('On@@module') : tr('Off@@module')}</span>`;
      return `<div class="mod-row"><div><strong>${m.name}</strong><p>${m.note}</p></div><div class="ctl">${levels}${trigger}${run}${ctl}</div></div>`;
    };
    $('#check-list').innerHTML = `<div class="grp-title">${tr('Core')}</div>${MODULES.filter((m) => m.group === 'core').map(row).join('')}
      <div class="grp-title">${tr('Extra')}</div>${MODULES.filter((m) => m.group === 'addon').map(row).join('')}`;
    sec.dataset.sealed = String(!!pr.sealed);
  }
  function tierAsk(tier) {
    const sealNote = project().seal_missing
      ? tr('This project’s Git history was sealed but the seal is missing in the workspace (deleting the file does not unseal it, and verification will report tampering). Confirm resealing (maus-gate reseal) before changing anything.')
      : (project().sealed ? tr('The project is sealed; keep the seal in place.') : tr('Apply all modules and triggers from the project’s requested-tier.json.'));
    return tr('{x1} Please change the check level of project “{x2}” from “{x3}” to “{x4}”. {sealNote}Tell me which files will change first, wait for my confirmation, and delete this record when done.', { x1: shortcut('-onboarding'), x2: ws(), x3: TIER_NAME[curTier()], x4: TIER_NAME[tier], sealNote });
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
    if (res.ok) toast(project().requested_tier ? tr('Saved, waiting to be applied') : tr('Check settings saved'));
  });
  on($('#tier-undo'), 'click', () => actions.requestProjectTier(curTier(), true));
  on($('#tier-apply'), 'click', () => { const t = project().requested_tier?.tier; if (t) sendToChat(tierAsk(t), tr('level change request')); });
  on($('#seal-cancel'), 'click', () => {
    sealedDraft = null;
    renderChecks();
    toast(tr('Draft changes discarded'));
  });
  on($('#seal-send'), 'click', async () => {
    const prompt = ($('#seal-prompt').value || '').trim();
    if (!prompt) return;
    await sendToChat(prompt, tr('sealed project change'));
  });
  const city = createCity({ $, on, actions, project, projName, hideTip, toast, openCopy });
  let returnToReport = null;
  function showCity(trigger) {
    returnToReport = openModalEl === MODALS.report ? { trigger: lastTrigger, index: rpIdx, track: ui.track } : null;
    hideTip();
    openModal('city', trigger);
    city.open('code');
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
      const command = ['ui', 'gate', 'security', 'prompt'].includes(m.id) ? tr('Use maus-gate verify --include-manual {id}.', { id: m.id }) : '';
      return sendToChat(tr('For project “{x1}” only, run “{name}” ({m}) once with the checks it needs, report the result the MAUS way, and keep it manual-only. {command}', { x1: ws(), name: m.name, m: modKey(m), command }), tr('manual check'));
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
        if (next.notes?.length) toast(joinList(next.notes.map((x) => tr(x))));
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
    if (res?.ok) toast(joinList((res.result?.notes || []).map((x) => tr(x))) || (project().requested_tier ? tr('Saved, waiting to be applied') : tr('Check settings saved')));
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
      ? tr('Connected{x1}', { x1: hostLabel ? ` · ${hostLabel}` : '' })
      : crossReady
        ? tr('Can deliver · {chHostLabel}', { chHostLabel })
        : tr('Standalone · {x1}', { x1: prefH !== 'auto' ? tr('for {targetLabel}', { targetLabel }) : (active.length ? tr('online: {x1}', { x1: active.join('/') }) : tr('copy to send')) });
    pill.innerHTML = `<span class="sq" aria-hidden="true"></span><span>${esc(label)}</span>`;
    const tipTitle = direct ? tr('Connected to a chat') : tr('Not connected to a chat (messages are copied)');
    const tipBody = active.length ? tr('Active on this project: {x1}', { x1: joinList(active) }) : tr('Click to choose the default tool in Settings');
    pill.dataset.tip = `${tipTitle}|${tipBody}`;
    const det = $('#route-detail');
    if (det) {
      det.textContent = active.length
        ? tr('Active on this project: {x1} · {x2}', { x1: joinList(active), x2: direct ? tr('sends directly or across clients') : tr('messages are copied for the target assistant') })
        : (direct ? tr('Messages can be sent to the target chat') : tr('When opened on its own, shows which assistant to send to'));
    }
  }
  on($('#route-pill'), 'click', () => go('settings'));
  on($('#channel-select'), 'change', (e) => {
    if (e.target.value && typeof actions.selectTargetChannel === 'function') actions.selectTargetChannel(e.target.value);
  });

  /* ---------------- Settings: prefs ---------------- */
  function renderLearn() {
    const p = D().prefs || {};
    $$('#lang-seg [data-lang]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.lang === getLang())));
    $$('#report-seg [data-report]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.report === (p.report || 'plain'))));
    $$('#ask-seg [data-ask]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.ask === (p.ask || 'brief'))));
    $$('#ambition-seg [data-ambition]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.ambition === (p.ambition || 'base'))));
    $$('#harness-seg [data-harness]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.harness === (p.preferred_harness || 'auto'))));
    $$('#branch-seg [data-branch]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.branch === (p.branch_policy || 'major'))));
    const ac = $('#set-autocommit');
    if (ac) ac.setAttribute('aria-checked', String(p.auto_commit_non_main === true));
    const rf = reframe();
    $('#set-reframe').setAttribute('aria-checked', String(rf.on));
    $('#rf-cfg').hidden = !rf.on;
    $$('#rf-show [data-rf-show]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.rfShow === rf.show)));
    renderRoutePill();
    syncSlides(false);
  }
  function reframe() {
    const r = D().prefs?.reframe || {};
    return { on: r.on === true, show: r.show || 'line' };
  }
  const saveReframe = async (patch) => {
    const res = await actions.savePrefs({ reframe: { ...reframe(), ...patch } });
    if (res && res.ok) toast(tr('Saved: reframing'));
  };
  on($('#set-reframe'), 'click', () => saveReframe({ on: !reframe().on }));
  on($('#rf-show'), 'click', (e) => {
    const b = e.target.closest('[data-rf-show]'); if (!b || b.dataset.rfShow === reframe().show) return;
    saveReframe({ show: b.dataset.rfShow });
  });
  on($('#lang-seg'), 'click', (e) => {
    const b = e.target.closest('[data-lang]');
    if (b && b.dataset.lang !== getLang()) actions.savePrefs({ lang: b.dataset.lang });
  });
  on($('#report-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-report]'); if (!b) return;
    const res = await actions.savePrefs({ report: b.dataset.report });
    if (res && res.ok) toast(tr('Saved: report style'));
  });
  on($('#ask-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-ask]'); if (!b) return;
    const res = await actions.savePrefs({ ask: b.dataset.ask });
    if (res && res.ok) toast(tr('Saved: questions before work'));
  });
  on($('#ambition-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-ambition]'); if (!b) return;
    const res = await actions.savePrefs({ ambition: b.dataset.ambition });
    if (res && res.ok) toast(tr('Saved: ambition'));
  });
  on($('#harness-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-harness]'); if (!b) return;
    const res = await actions.savePrefs({ preferred_harness: b.dataset.harness });
    if (res && res.ok) toast(tr('Saved: default tool'));
  });
  on($('#branch-seg'), 'click', async (e) => {
    const b = e.target.closest('[data-branch]'); if (!b) return;
    const res = await actions.savePrefs({ branch_policy: b.dataset.branch });
    if (res && res.ok) toast(tr('Saved: branching'));
  });
  on($('#set-autocommit'), 'click', async () => {
    const cur = D().prefs?.auto_commit_non_main === true;
    const res = await actions.savePrefs({ auto_commit_non_main: !cur });
    if (res && res.ok) toast(!cur ? tr('On: auto-commit outside main') : tr('Off: auto-commit outside main'));
  });

  /* ---------------- Global principles (habits) ---------------- */
  function myHabits() {
    const g = (D().habits?.habits || []).filter((h) => h.enabled !== false)
      .map((h) => ({ id: h.id, kind: habitKind(h.trigger), scope: 'global', text: h.rule, from: h.updated_at ? fmtDay(h.updated_at) : '', raw: h }));
    const p = (D().project_habits?.habits || [])
      .map((h) => ({ id: h.id, kind: habitKind(h.trigger), scope: 'project', text: h.rule, from: h.updated_at ? fmtDay(h.updated_at) : '', raw: h }));
    return [...g, ...p];
  }
  const scopeLabel = (h) => (h.scope === 'global' ? tr('Global') : tr('This project'));
  function habRow(h) {
    const acts = `<button class="chip is-ghost" type="button" data-hab-off="${esc(h.id)}" data-scope="${h.scope}">${h.scope === 'project' ? tr('Remove@@habit') : tr('Turn off')}</button>`;
    const from = h.from ? ` · ${esc(h.from)}` : '';
    return `<li class="hab" data-hab="${esc(h.id)}"><strong class="hab-t"><span class="kind">${KIND[h.kind]}</span><span class="tx">${esc(h.text)}</span></strong><small>${scopeLabel(h)}${from}</small><span class="acts">${acts}</span></li>`;
  }
  function renderHabits() {
    const mine = myHabits();
    const g = mine.filter((h) => h.scope === 'global').length;
    $('#hab-sum').textContent = tr('Global {g} · This project {x2}', { g, x2: mine.length - g });
    $$('#hab-filter [data-hk]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.hk === ui.habKind)));
    $$('#hab-scope [data-hs]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.hs === ui.habScope)));
    const list = mine.filter((h) => (ui.habKind === 'all' || h.kind === ui.habKind) && (ui.habScope === 'all' || h.scope === ui.habScope));
    $('#hab-list').innerHTML = list.length ? list.map((h) => habRow(h)).join('')
      : `<li class="hab"><small>${ui.habKind !== 'all' || ui.habScope !== 'all' ? tr('No matches') : tr('No principles yet')}</small></li>`;
  }
  function newHabitId(text, used) {
    const base = (String(text).toLowerCase().match(/[a-z0-9]+/g) || []).join('-').slice(0, 30).replace(/-+$/, '') || 'rule';
    let id = base; let n = 2;
    while (used.has(id)) { id = `${base.slice(0, 34)}-${n}`; n += 1; }
    return id;
  }
  on($('#hab-add'), 'submit', async (e) => {
    e.preventDefault();
    const text = $('#hab-add-text').value.trim();
    if (!text) return;
    const scope = $('#hab-add-scope').value === 'project' && ws() ? 'project' : 'global';
    const trigger = $('#hab-add-kind').value === 'ui' ? 'ui' : 'code';
    const cur = scope === 'project' ? (D().project_habits?.habits || []) : (D().habits?.habits || []);
    const entry = { id: newHabitId(text, new Set(cur.map((x) => x.id))), trigger, rule: text.slice(0, 240), user_phrase_hint: '', action: 'auto_precheck_rework', enabled: true, source: 'manual', tags: [], scale: 'any' };
    const res = scope === 'project' ? await actions.saveProjectHabits([...cur, entry]) : await actions.saveHabits([...cur, entry]);
    if (res && res.ok !== false) { $('#hab-add-text').value = ''; toast(tr('Added')); }
  });
  on(rootEl, 'click', async (e) => {
    const hk = e.target.closest('[data-hk]'); if (hk) { ui.habKind = hk.dataset.hk; renderHabits(); return; }
    const hs = e.target.closest('[data-hs]'); if (hs) { ui.habScope = hs.dataset.hs; renderHabits(); return; }
    const off = e.target.closest('[data-hab-off]');
    if (off) {
      const id = off.dataset.habOff;
      if (off.dataset.scope === 'project') await actions.saveProjectHabits((D().project_habits?.habits || []).filter((x) => x.id !== id));
      else await actions.saveHabits((D().habits?.habits || []).map((x) => (x.id === id ? { ...x, enabled: false } : x)));
    }
  });

  /* ---------------- Sliding segments + tips ---------------- */
  function syncSlides(animate) {
    $$('.seg.slide').forEach((seg) => {
      const btns = [...seg.querySelectorAll('button:not([hidden])')];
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
  const MODALS = { city: $('#m-city'), style: $('#m-style'), habits: $('#m-habits'), tool: $('#m-tool'), ready: $('#m-ready'), app: $('#m-app'), report: $('#m-report'), quality: $('#m-quality'), copy: $('#m-copy'), backup: $('#m-backup'), issue: $('#m-issue') };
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
  Object.values(MODALS).filter(Boolean).forEach((m) => {
    const box = m.querySelector('.modal-box');
    box.tabIndex = -1;
    on(box, 'transitionend', (e) => { if (e.target === box && e.propertyName === 'opacity' && openModalEl !== m) m.inert = true; });
  });
  on(rootEl, 'click', (e) => {
    const o = e.target.closest('[data-open]');
    if (o) {
      const name = o.dataset.open;
      if (name === 'habits') renderHabits();
      if (name === 'ready') { boxTab = o.dataset.boxTab || (readyDrafts().length ? 'ready' : 'archived'); renderReady(); }
      if (name === 'tool') syncRegPrompt();
      if (name === 'backup') setBkTab(o.dataset.tab || 'export');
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
    if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && openModalEl === MODALS.report && !e.altKey && !e.metaKey && !e.ctrlKey) { e.preventDefault(); slideTrack(e.key === 'ArrowRight' ? 1 : -1); return; }
    if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && e.target.matches('[data-bktab]')) setBkTab(e.target.dataset.bktab === 'export' ? 'import' : 'export', true);
  });
  // Manual-copy dialog: used when neither the host nor the clipboard accepted the text.
  function openCopy(label, text, reason) {
    $('#cp-title').textContent = label || tr('Send by hand');
    $('#cp-lead').textContent = reason || tr('Automatic sending failed. Select all the text below, copy it and paste it into the chat');
    $('#cp-text').value = text;
    openModal('copy');
    requestAnimationFrame(() => $('#cp-text').select());
  }

  /* ---------------- Portable profile (backup) ---------------- */
  const todayStr = () => new Date().toISOString().slice(0, 10);
  let exportJson = '';
  function setStatus(msg, err) { const st = $('#bk-status'); if (!st) return; st.textContent = msg; st.classList.toggle('is-err', !!err); }
  function setBkTab(tab, focus) {
    $$('[data-bktab]').forEach((b) => { const sel = b.dataset.bktab === tab; b.setAttribute('aria-selected', String(sel)); b.tabIndex = sel ? 0 : -1; if (sel && focus) b.focus(); });
    $('#panel-export').hidden = tab !== 'export'; $('#panel-import').hidden = tab !== 'import';
    setStatus('');
  }
  on(rootEl, 'click', (e) => { const b = e.target.closest('[data-bktab]'); if (b) setBkTab(b.dataset.bktab); });
  function download(name, text) {
    const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
    const link = document.createElement('a'); link.href = url; link.download = name;
    document.body.appendChild(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  let savedPath = '';
  const revealLabel = () => (/mac/i.test(navigator.platform || navigator.userAgent) ? tr('Show in Finder') : tr('Show in folder'));
  on($('#do-export'), 'click', async () => {
    const btn = $('#do-export'); btn.disabled = true;
    setStatus(tr('Saving…'));
    const res = await actions.exportMausProfile({ save: true });
    btn.disabled = false;
    if (!res.ok) { setStatus(res.error || tr('Could not save'), true); return; }
    exportJson = res.bundle_json; savedPath = res.saved_path || '';
    const s = res.summary || {};
    const fileName = savedPath ? baseName(savedPath) : `maus-profile-${todayStr()}.json`;
    $('#pkg-name').textContent = fileName;
    $('#pkg-size').textContent = tr('About {x1} KB', { x1: (new Blob([exportJson]).size / 1024).toFixed(1) });
    $('#pkg-list').innerHTML = [tr('{n} {n|preference|preferences}', { n: (s.prefs || []).length }), tr('{habits} global {habits|principle|principles}', { habits: s.habits || 0 }), tr('{packs} personal {packs|style|styles}', { packs: s.packs || 0 })].map((t) => `<li>${esc(t)}</li>`).join('');
    $('#pkg').hidden = false; $('#do-copy').hidden = false;
    $('#pkg-where').hidden = !savedPath; $('#pkg-path').textContent = savedPath;
    const canReveal = !!savedPath && actions.canRevealProfileBackup && actions.canRevealProfileBackup();
    $('#do-reveal').hidden = !canReveal; $('#do-reveal').textContent = revealLabel();
    $('#dl-label').textContent = tr('Save another copy');
    if (savedPath) { setStatus(tr('Saved: {fileName}', { fileName })); return; }
    // No host file access (opened as a plain web page): fall back to a browser download.
    try { download(fileName, exportJson); setStatus(tr('Downloaded: {fileName}', { fileName })); }
    catch { openCopy(tr('Copy backup'), exportJson, tr('Could not download')); }
  });
  on($('#do-reveal'), 'click', async () => { if (savedPath) await actions.revealProfileBackup(savedPath); });
  on($('#do-copy'), 'click', async () => {
    try { await navigator.clipboard.writeText(exportJson); setStatus(tr('Copied')); }
    catch { openCopy(tr('Copy backup'), exportJson, tr('Clipboard unavailable')); }
  });
  let importReady = '';
  async function readFile(f) {
    if (!f) return;
    try { $('#imp-text').value = await f.text(); setStatus(tr('Read {name}', { name: f.name })); previewImport(); }
    catch { setStatus(tr('Could not read the file'), true); }
  }
  on($('#imp-file'), 'change', (e) => readFile(e.target.files?.[0]));
  const drop = $('#drop');
  ['dragenter', 'dragover'].forEach((t) => on(drop, t, (e) => { e.preventDefault(); drop.classList.add('is-over'); }));
  ['dragleave', 'drop'].forEach((t) => on(drop, t, (e) => { e.preventDefault(); drop.classList.remove('is-over'); }));
  on(drop, 'drop', (e) => readFile(e.dataTransfer.files?.[0]));
  on($('#imp-text'), 'input', () => { importReady = ''; $('#do-merge').disabled = true; $('#imp-preview').hidden = true; });
  async function previewImport() {
    const raw = $('#imp-text').value.trim();
    const pv = $('#imp-preview'); importReady = ''; $('#do-merge').disabled = true; pv.hidden = true;
    if (!raw) { setStatus(tr('No file selected'), true); return; }
    try { JSON.parse(raw); } catch { setStatus(tr('Not valid JSON'), true); return; }
    setStatus(tr('Comparing…'));
    const res = await actions.importMausProfile(raw, 'merge', true);
    if (!res.ok) { setStatus(res.error || tr('Not a portable profile'), true); return; }
    const s = res.summary || {};
    const pu = s.prefs_updated || [];
    const items = [
      [pu.length ? tr('{n} {n|preference|preferences}', { n: pu.length }) : tr('Preferences unchanged'), !pu.length],
      [tr('Global principles +{habits_added} · {habits_updated} changed', { habits_added: s.habits_added || 0, habits_updated: s.habits_updated || 0 }), !(s.habits_added || s.habits_updated)],
      [tr('Styles +{packs_added} · {packs_updated} changed', { packs_added: s.packs_added || 0, packs_updated: s.packs_updated || 0 }), !(s.packs_added || s.packs_updated)],
    ];
    pv.innerHTML = items.map(([t, skip]) => `<li class="${skip ? 'is-skip' : ''}">${esc(t)}</li>`).join('');
    pv.hidden = false;
    anim(pv, [{ opacity: 0, transform: 'translateY(-4px)' }, { opacity: 1, transform: 'none' }], { duration: 320, easing: EASE_OUT });
    const any = items.some(([, skip]) => !skip);
    importReady = any ? raw : '';
    $('#do-merge').disabled = !any;
    setStatus(any ? '' : tr('No changes'));
  }
  on($('#do-parse'), 'click', previewImport);
  on($('#do-merge'), 'click', async () => {
    if (!importReady) return;
    $('#do-merge').disabled = true;
    const res = await actions.importMausProfile(importReady, 'merge', false);
    if (!res.ok) { setStatus(res.error || tr('Could not merge'), true); $('#do-merge').disabled = false; return; }
    importReady = ''; setStatus(tr('Merged'));
  });

  /* ---------------- Redacted issue report ---------------- */
  let issueRep = null;
  function setIssueStatus(msg, err) { const st = $('#is-status'); if (!st) return; st.textContent = msg; st.classList.toggle('is-err', !!err); }
  on($('#is-text'), 'input', () => { issueRep = null; $('#is-out').hidden = true; setIssueStatus(''); });
  on($('#is-build'), 'click', async () => {
    const btn = $('#is-build'); btn.disabled = true;
    setIssueStatus(tr('Generating…'));
    const res = await actions.buildIssueReport($('#is-text').value, $('#is-cat').value);
    btn.disabled = false;
    if (!res.ok) { issueRep = null; $('#is-out').hidden = true; setIssueStatus(res.error || tr('Could not generate'), true); return; }
    issueRep = res;
    $('#is-preview').textContent = `${res.title}\n\n${res.body}`;
    $('#is-out').hidden = false;
    setIssueStatus('');
  });
  on($('#is-copy'), 'click', async () => {
    if (!issueRep) return;
    const text = `${issueRep.title}\n\n${issueRep.body}`;
    try { await navigator.clipboard.writeText(text); setIssueStatus(tr('Copied')); }
    catch { openCopy(tr('Copy issue report'), text, tr('Clipboard unavailable')); }
  });
  on($('#is-open'), 'click', async () => {
    if (!issueRep?.url) return;
    if (!issueRep.body_in_url) {
      // Body too long for a prefilled link: put it on the clipboard so the user can paste it.
      try { await navigator.clipboard.writeText(issueRep.body); setIssueStatus(tr('Text copied. Paste it in')); }
      catch { setIssueStatus(tr('Copy the text first'), true); }
    }
    actions.openExternalUrl(issueRep.url);
  });

  /* ---------------- Search ---------------- */
  const sIn = $('#search-in'); const sPop = $('#search-pop');
  let sHits = []; let sIdx = -1;
  const norm = (s) => String(s || '').toLowerCase();
  function searchIndex() {
    const out = [];
    (D().saved_projects || []).forEach((p) => out.push({ type: tr('Project'), label: p.name || baseName(p.workspace_path), sub: p.workspace_path, hay: [p.name, p.workspace_path, p.package_label], go: () => { go('home'); if (p.workspace_path !== ws()) actions.selectProject(p.workspace_path); } }));
    packs().forEach((p) => out.push({ type: tr('Styles'), label: p.name || p.id, sub: p.plain_summary || '', hay: [p.name, p.id, p.plain_summary, ...(p.tags?.category || []), ...(p.tags?.vibe || []), ...(p.tags?.custom || [])], go: () => { go('styles'); if (fillDetail(packKeyOf(p))) openModal('style', sIn); } }));
    myHabits().forEach((h) => out.push({ type: tr('Principle'), label: h.text, sub: `${KIND[h.kind]} · ${scopeLabel(h)}`, hay: [h.text], go: () => { ui.habKind = 'all'; ui.habScope = 'all'; renderHabits(); openModal('habits', sIn); } }));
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
      : ('<p class="sr-empty">' + tr('Nothing found. Try a project, a style, a tag or words from a habit') + '</p>');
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
  let settled = false; // the first layout with project data is placed, not animated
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
    const ovKey = [S.canvas, live, d.saved_projects, d.spokesperson, d.habits, d.project_habits, d.live_session, d.prefs?.reframe, d.custom_tools, d.design_tools, (d.packs || []).length, [...ui.skipTodos]];
    if (changed('overview', ovKey) || first) {
      renderHandover(); renderIssues(); renderDrafts(); renderChart(false); renderProjects(); renderTodos(); renderBackupCard();
      layout(!first && settled);
      settled = Boolean(pr.loaded);
      if (openModalEl === MODALS.ready) renderReady();
      if (openModalEl === MODALS.report) renderReport();
      if (openModalEl === MODALS.quality) renderQualityModal();
      if (openModalEl === MODALS.city) city.syncTabs();
    }
    if (changed('canvas', [S.canvas]) && ui.view === 'canvas') renderBoard();
    if (changed('packs', [d.packs, root.dataset.theme]) || first) {
      ui.picks = ui.picks.filter((k) => packBy(k));
      renderGallery(); renderTray();
    }
    if (changed('tools', [d.design_tools, d.custom_tools]) || first) { renderTools(); if (openModalEl === MODALS.app) renderDrawer(); }
    if (changed('settings', [pr.modules, pr.manual, pr.preset, pr.sealed, pr.seal_missing, pr.profile_exists, pr.loaded, pr.package_label, pr.requested_tier, d.prefs, d.delivery_route, S.hostCapabilities, S.targetChannels, S.selectedChannelId]) || first) { renderChecks(); renderLearn(); }
    if (changed('habits', [d.habits, d.project_habits]) || first) renderHabits();
    if (S.toastText && S.toastText !== lastToast) toast(S.toastText);
    lastToast = S.toastText;
    if (S.errorMessage && S.errorMessage !== lastErr) toast(S.errorMessage, null, true);
    lastErr = S.errorMessage;
    const cf = S.copyFallbackModal;
    if (cf && cf !== lastCopy) openCopy(cf.label ? tr('Send by hand: {label}', { label: cf.label }) : tr('Send by hand'), cf.text, cf.reason);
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
  go(startView || lastRouteView, true);
  if (ui.picks.length && ui.view === 'styles') { trayWrap.hidden = false; trayWrap.classList.add('is-on'); }

  return () => {
    if (typeof unsubscribe === 'function') unsubscribe();
    cleanups.forEach((fn) => fn());
    clearTimeout(toastTimer); clearTimeout(tipTimer);
    root.style.overflow = '';
    rootEl.innerHTML = '';
  };
}
