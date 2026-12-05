import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from '@modelcontextprotocol/ext-apps/app-with-deps';

const SAFE_COLOR_RE = /^(#[0-9a-fA-F]{3,8}|rgba?\([0-9., %]+\))$/;
const CATEGORY_LABELS = {
  all: '全部',
  workbench: '工作台 / 配置',
  ledger: '账本 / 工具',
  reading: '阅读 / 文档',
  landing: '展示 / 发布',
};

const STANDALONE_PREVIEW_STATE = {
  version: '0.8.0-beta',
  title: 'MAUS Studio (独立预览)',
  prefs: { report: 'plain', ask: 'brief', lang: 'zh', lang_auto: false, updated_at: '2026-12-05' },
  taste_profile: {
    schema: 'ui-taste-1',
    default_mode: 'standard',
    whitespace_pref: 'balanced',
    studio_skin: 'editorial',
    liked_traits: ['单栏清爽阅读感', '克制点缀色'],
    disliked_traits: ['营销口号腔', '四宫格假大空卡片'],
    copy_voice: '直白交代事实和数字，少用感叹号与夸张修辞',
    updated_at: '2026-12-05',
  },
  packs: [
    {
      id: 'editorial-paper',
      name: 'Editorial Paper',
      mode: 'standard',
      source: 'builtin',
      layout_archetype: 'single-column-ledger',
      plain_summary: '偏纸张阅读感的单栏记录页，宽边距配克制朱红重点。',
      color_rationale: '暖米纸底减少长看刺眼，朱红留给核心确认按钮。',
      copy_voice: '直白交代数字与动作，不用口号。',
      tags: { category: ['ledger', 'reading'], surface: ['desktop-wide', 'side-pane-390'], vibe: ['editorial'] },
      not_for: ['多栏监控墙', '夸张促销着陆页'],
      dials: { density: 4, variance: 7, motion: 2 },
      contrast_ok: true,
      contrast_issues: [],
      has_design: false,
      has_specimen: false,
      tokens: {
        light: { '--ui-bg': '#f7f3eb', '--ui-surface': '#fffdf8', '--ui-surface-muted': '#efe8da', '--ui-border': '#d5cbb8', '--ui-text': '#1c1917', '--ui-accent': '#9f2d20', '--ui-accent-contrast': '#fffdf8', '--ui-radius': '4px' },
        dark: { '--ui-bg': '#171513', '--ui-surface': '#201d1a', '--ui-surface-muted': '#2a2621', '--ui-border': '#3d362f', '--ui-text': '#f3ede2', '--ui-accent': '#e06d58', '--ui-accent-contrast': '#171513', '--ui-radius': '4px' },
      },
    },
    {
      id: 'utilitarian-grid',
      name: 'Utilitarian Grid',
      mode: 'standard',
      source: 'builtin',
      layout_archetype: 'compact-workbench',
      plain_summary: '左索引条 + 宽表格工作台，为快速扫读与高频操作设计。',
      copy_voice: '短动词按钮与精确报错。',
      tags: { category: ['workbench', 'ledger'], surface: ['desktop-wide', 'side-pane-390'], vibe: ['precision'] },
      not_for: ['长篇叙事文章', '纯品牌情绪展示'],
      dials: { density: 8, variance: 3, motion: 1 },
      contrast_ok: true,
      contrast_issues: [],
      has_design: false,
      has_specimen: false,
      tokens: {
        light: { '--ui-bg': '#f1f3f5', '--ui-surface': '#ffffff', '--ui-surface-muted': '#e5e9ef', '--ui-border': '#b8c2ce', '--ui-text': '#111827', '--ui-accent': '#1d4ed8', '--ui-accent-contrast': '#ffffff', '--ui-radius': '2px' },
        dark: { '--ui-bg': '#0f1318', '--ui-surface': '#161b22', '--ui-surface-muted': '#1f2630', '--ui-border': '#303947', '--ui-text': '#e6edf3', '--ui-accent': '#60a5fa', '--ui-accent-contrast': '#0f1318', '--ui-radius': '2px' },
      },
    },
    {
      id: 'warm-studio',
      name: 'Warm Studio',
      mode: 'standard',
      source: 'builtin',
      layout_archetype: 'spotlight-cards',
      plain_summary: '一条陶土聚光横带配充裕留白，干净不拥挤的日常工具。',
      copy_voice: '温和直白说明下一步。',
      tags: { category: ['ledger', 'workbench'], surface: ['desktop-wide', 'side-pane-390'], vibe: ['warm'] },
      not_for: ['高密度终端监控表', '硬核粗野风格展示'],
      dials: { density: 5, variance: 5, motion: 4 },
      contrast_ok: true,
      contrast_issues: [],
      has_design: false,
      has_specimen: false,
      tokens: {
        light: { '--ui-bg': '#faf6f1', '--ui-surface': '#ffffff', '--ui-surface-muted': '#f2ebe1', '--ui-border': '#dfd3c3', '--ui-text': '#2a211b', '--ui-accent': '#b54d29', '--ui-accent-contrast': '#ffffff', '--ui-radius': '10px' },
        dark: { '--ui-bg': '#1b1613', '--ui-surface': '#251e1a', '--ui-surface-muted': '#312822', '--ui-border': '#473a32', '--ui-text': '#f5ede5', '--ui-accent': '#e57c55', '--ui-accent-contrast': '#1b1613', '--ui-radius': '10px' },
      },
    },
    {
      id: 'kinetic-poster',
      name: 'Kinetic Poster',
      mode: 'creative',
      source: 'builtin',
      layout_archetype: 'asymmetric-poster',
      plain_summary: '海报级标题与 58/42 错落排版，适合发布页与作品展示。',
      copy_voice: '短句有力，用真实数据说话。',
      tags: { category: ['landing'], surface: ['desktop-wide'], vibe: ['expressive'] },
      not_for: ['日常记账工具', '窄侧边栏设置面板'],
      dials: { density: 5, variance: 9, motion: 5 },
      contrast_ok: true,
      contrast_issues: [],
      has_design: false,
      has_specimen: false,
      tokens: {
        light: { '--ui-bg': '#f6f4ec', '--ui-surface': '#ffffff', '--ui-surface-muted': '#ebe6d7', '--ui-border': '#141413', '--ui-text': '#141413', '--ui-accent': '#d9381e', '--ui-accent-contrast': '#fffdf7', '--ui-radius': '0px' },
        dark: { '--ui-bg': '#111110', '--ui-surface': '#1b1b18', '--ui-surface-muted': '#262520', '--ui-border': '#e8e3d3', '--ui-text': '#f6f4ec', '--ui-accent': '#c8f135', '--ui-accent-contrast': '#111110', '--ui-radius': '0px' },
      },
    },
    {
      id: 'demo-workbench-archive',
      name: '已提取档案示例',
      mode: 'standard',
      source: 'personal',
      layout_archetype: 'compact-workbench',
      plain_summary: '演示带 DESIGN.md 与活页标本的个人风格档案。',
      copy_voice: '简洁直观的设置项描述。',
      tags: { category: ['workbench'], surface: ['desktop-wide', 'side-pane-390'], vibe: ['instrument'] },
      not_for: ['营销落地页'],
      dials: { density: 7, variance: 4, motion: 2 },
      contrast_ok: true,
      contrast_issues: [],
      has_design: true,
      has_specimen: true,
      tokens: {
        light: { '--ui-bg': '#f3f4f6', '--ui-surface': '#ffffff', '--ui-surface-muted': '#e5e7eb', '--ui-border': '#cbd5e1', '--ui-text': '#0f172a', '--ui-accent': '#1648b8', '--ui-accent-contrast': '#ffffff', '--ui-radius': '2px' },
        dark: { '--ui-bg': '#0f172a', '--ui-surface': '#1e293b', '--ui-surface-muted': '#334155', '--ui-border': '#475569', '--ui-text': '#f8fafc', '--ui-accent': '#60a5fa', '--ui-accent-contrast': '#0f172a', '--ui-radius': '2px' },
      },
    },
  ],
  project: {
    loaded: true,
    workspace_path: '/workspace/demo-app',
    profile_exists: true,
    package_label: '标准',
    preset: 'medium',
    modules: ['delivery', 'critique:brief', 'review', 'security:light', 'ui'],
    high_risk_paths: '',
    sealed: false,
    seal_reason: '',
    editable: true,
    frontend_pack: {
      present: true,
      path: '/workspace/demo-app/docs/spec/03-frontend-pack.md',
      sections: {
        'Aesthetic Dials & Memorability': '密度 4 / 张力 7 / 动效 2；单栏记录区为主角，次要开关收进角落',
        'Anti-Slop List': '禁用四宫格统计墙与渐变徽章；用直白动词写按钮',
      },
    },
  },
};

function safeColor(val, fallback) {
  const s = typeof val === 'string' ? val.trim() : '';
  return SAFE_COLOR_RE.test(s) ? s : fallback;
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'className') node.className = v;
    else if (k === 'textContent') node.textContent = v;
    else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2).toLowerCase(), v);
    else if (v === true) node.setAttribute(k, '');
    else node.setAttribute(k, String(v));
  }
  for (const child of children.flat()) {
    if (child === undefined || child === null || child === false) continue;
    node.appendChild(typeof child === 'string' ? document.createTextNode(child) : child);
  }
  return node;
}

const isStandalone = window.parent === window;
const app = isStandalone ? null : new App({ name: 'MAUS Studio', version: '0.8.0-beta' }, {});

let activeTab = 'taste';
let packPreviewTheme = 'light';
let categoryFilter = 'all';
let tasteDrawerOpen = false;
let showImportDrawer = false;
let exportedBundleText = '';
let exportedPackId = '';
let detailModalPack = null;
let selectedPackIds = new Set(['editorial-paper', 'utilitarian-grid']);
let draftCount = 3;
let atelierFocusedId = '';
let pendingDeleteId = '';
let draftCustomLang = '';
let hostCaps = {};
let receivedToolResult = false;

let currentState = isStandalone
  ? structuredClone(STANDALONE_PREVIEW_STATE)
  : {
      version: '0.8.0-beta',
      title: 'MAUS Studio',
      prefs: { report: 'plain', ask: 'brief', lang: '', lang_auto: false, updated_at: '' },
      taste_profile: {
        schema: 'ui-taste-1',
        default_mode: 'standard',
        whitespace_pref: 'balanced',
        studio_skin: 'editorial',
        liked_traits: [],
        disliked_traits: [],
        copy_voice: '',
        updated_at: '',
      },
      packs: [],
      project: { loaded: false, workspace_path: '', profile_exists: false, modules: [], frontend_pack: { present: false, sections: {} } },
    };

const dom = {
  title: document.getElementById('studio-title'),
  version: document.getElementById('studio-version'),
  saveStatus: document.getElementById('save-status'),
  standaloneThemeBtn: document.getElementById('standalone-theme-btn'),
  alertBanner: document.getElementById('alert-banner'),
  skinBtns: Array.from(document.querySelectorAll('.skin-btn')),
  tabButtons: Array.from(document.querySelectorAll('.tab-btn')),
  panels: {
    taste: document.getElementById('panel-taste'),
    prefs: document.getElementById('panel-prefs'),
    project: document.getElementById('panel-project'),
  },
};

function setStatus(text, mode = 'idle') {
  dom.saveStatus.textContent = text;
  dom.saveStatus.classList.remove('is-saving', 'is-error');
  if (mode === 'saving') dom.saveStatus.classList.add('is-saving');
  if (mode === 'error') dom.saveStatus.classList.add('is-error');
}

function showBanner(text, kind = 'error') {
  if (!text) {
    dom.alertBanner.classList.add('hidden');
    dom.alertBanner.textContent = '';
    return;
  }
  dom.alertBanner.textContent = text;
  dom.alertBanner.className = 'alert-banner';
  if (kind === 'info') dom.alertBanner.classList.add('is-info');
  else if (kind === 'warn') dom.alertBanner.classList.add('is-warn');
}

function applySkin(skin) {
  const valid = skin === 'workbench' || skin === 'atelier' ? skin : 'editorial';
  document.documentElement.setAttribute('data-studio-skin', valid);
  dom.skinBtns.forEach((b) => b.classList.toggle('active', b.dataset.skin === valid));
}

function applyState(next) {
  if (!next || typeof next !== 'object') return;
  const target = next.state && typeof next.state === 'object' ? next.state : next;
  if (!target.prefs && !target.taste_profile && !target.packs) return;
  currentState = target;
  draftCustomLang = currentState.prefs?.lang || '';
  renderAll();
}

async function callServer(toolName, args = {}) {
  showBanner('');
  setStatus('保存中…', 'saving');
  if (isStandalone) {
    if (toolName === 'app_get_pack_detail') {
      setStatus('独立预览', 'idle');
      return {
        ok: true,
        pack_id: args.pack_id,
        design_md: '## Category Fit\nworkbench / side-pane-390\n\n## Signature Anchors\n- Crisp 1px hairlines and compact calibration controls.',
        specimen_html: '<!DOCTYPE html><html><body style="font-family:sans-serif;padding:16px;background:#f3f4f6;color:#0f172a;"><h3>Live Specimen Preview</h3><p>Compact workbench tokens + tabular numbers.</p></body></html>',
      };
    }
    setStatus('预览模式', 'idle');
    showBanner('当前处于独立预览；在插件面板中打开会直接写入你的本地配置。', 'warn');
    return { ok: true, state: currentState };
  }
  try {
    const res = await app.callServerTool({ name: toolName, arguments: args });
    const sc = res?.structuredContent;
    if (res?.isError || sc?.ok === false) {
      const msg = sc?.error || res?.content?.[0]?.text || '操作未成功';
      setStatus('未保存', 'error');
      showBanner(msg, 'error');
      return null;
    }
    if (sc?.state) applyState(sc.state);
    else if (sc?.prefs || sc?.packs) applyState(sc);
    setStatus('已保存', 'idle');
    return sc || {};
  } catch (err) {
    setStatus('连接异常', 'error');
    showBanner(`调用失败：${err?.message || String(err)}`, 'error');
    return null;
  }
}

async function saveProfilePatch(patch) {
  const prev = structuredClone(currentState);
  const profile = currentState.taste_profile || {};
  const wsPath = currentState.project?.workspace_path || '';
  const next = {
    default_mode: patch.default_mode ?? profile.default_mode ?? 'standard',
    whitespace_pref: patch.whitespace_pref ?? profile.whitespace_pref ?? 'balanced',
    studio_skin: patch.studio_skin ?? profile.studio_skin ?? 'editorial',
    copy_voice: patch.copy_voice ?? profile.copy_voice ?? '',
    liked_traits: patch.liked_traits ?? profile.liked_traits ?? [],
    disliked_traits: patch.disliked_traits ?? profile.disliked_traits ?? [],
    workspace_path: wsPath,
  };
  currentState.taste_profile = { ...profile, ...next };
  renderAll();
  const res = await callServer('app_save_taste_profile', next);
  if (!res) {
    currentState = prev;
    renderAll();
  }
}

function miniWireframe(pack) {
  const t = pack.tokens?.[packPreviewTheme] || pack.tokens?.light || {};
  const bg = safeColor(t['--ui-bg'], '#f6f6f4');
  const surf = safeColor(t['--ui-surface'], '#ffffff');
  const muted = safeColor(t['--ui-surface-muted'], '#e5e5e5');
  const bd = safeColor(t['--ui-border'], '#d4d4d8');
  const text = safeColor(t['--ui-text'], '#111111');
  const acc = safeColor(t['--ui-accent'], '#1d4ed8');
  const accInk = safeColor(t['--ui-accent-contrast'], '#ffffff');
  const arch = pack.layout_archetype || 'spotlight-cards';

  const box = el('div', {
    className: 'mini-wire',
    style: `background:${bg}; border:1px solid ${bd}; color:${text};`,
  });

  if (arch === 'single-column-ledger') {
    box.appendChild(
      el(
        'div',
        { style: `width:58%; margin:2px auto 0; background:${surf}; border:1px solid ${bd}; padding:5px; display:flex; flex-direction:column; gap:4px;` },
        el('div', { className: 'mw-row' }, el('div', { className: 'mw-bar', style: `width:48%; background:${text};` }), el('div', { className: 'mw-bar', style: `width:22%; margin-left:auto; background:${acc};` })),
        el('div', { className: 'mw-line', style: `width:92%; background:${text};` }),
        el('div', { className: 'mw-line', style: `width:78%; background:${text};` }),
        el('div', { className: 'mw-line', style: `width:84%; background:${text};` }),
      ),
    );
  } else if (arch === 'compact-workbench') {
    box.appendChild(
      el(
        'div',
        { style: 'display:grid; grid-template-columns:28% 1fr; gap:5px; height:100%;' },
        el(
          'div',
          { style: `background:${muted}; border:1px solid ${bd}; padding:4px; display:flex; flex-direction:column; gap:4px;` },
          el('div', { className: 'mw-bar', style: `width:85%; background:${acc};` }),
          el('div', { className: 'mw-line', style: `width:90%; background:${text};` }),
          el('div', { className: 'mw-line', style: `width:72%; background:${text};` }),
        ),
        el(
          'div',
          { style: `background:${surf}; border:1px solid ${bd}; padding:4px; display:flex; flex-direction:column; gap:4px;` },
          el('div', { className: 'mw-row' }, el('div', { className: 'mw-bar', style: `width:36%; background:${text};` }), el('div', { className: 'mw-bar', style: `width:24%; margin-left:auto; background:${acc};` })),
          el('div', { className: 'mw-line', style: `width:100%; background:${text};` }),
          el('div', { className: 'mw-line', style: `width:80%; background:${text};` }),
        ),
      ),
    );
  } else if (arch === 'asymmetric-poster') {
    box.appendChild(
      el(
        'div',
        { style: 'display:grid; grid-template-columns:58% 1fr; gap:5px; height:100%;' },
        el(
          'div',
          { style: `background:${surf}; border:1px solid ${bd}; padding:5px; display:flex; flex-direction:column; justify-content:space-between;` },
          el('div', { className: 'mw-bar', style: `width:86%; height:9px; background:${text};` }),
          el('div', { className: 'mw-row' }, el('div', { className: 'mw-line', style: `width:42%; background:${text};` }), el('div', { className: 'mw-bar', style: `width:26%; background:${acc};` })),
        ),
        el(
          'div',
          { style: `background:${muted}; border:1px solid ${bd}; padding:4px; display:flex; align-items:flex-end; gap:3px;` },
          [38, 68, 52, 86].map((h, i) => el('div', { style: `flex:1; height:${h}%; background:${i === 3 ? acc : text};` })),
        ),
      ),
    );
  } else {
    box.appendChild(
      el(
        'div',
        { style: `background:${acc}; color:${accInk}; padding:3px 6px; display:flex; justify-content:space-between; font-size:9px; font-weight:700;` },
        '主聚焦区',
        '主按钮',
      ),
    );
    box.appendChild(
      el(
        'div',
        { style: 'display:grid; grid-template-columns:1fr 1fr; gap:5px; flex:1;' },
        el('div', { style: `background:${surf}; border:1px solid ${bd}; padding:5px;` }, el('div', { className: 'mw-line', style: `width:74%; background:${text};` })),
        el('div', { style: `background:${surf}; border:1px solid ${bd}; padding:5px;` }, el('div', { className: 'mw-line', style: `width:60%; background:${text};` })),
      ),
    );
  }
  return box;
}

function buildTasteEditorContent() {
  const profile = currentState.taste_profile || {};
  const voiceInput = el('input', {
    type: 'text',
    className: 'text-input',
    value: profile.copy_voice || '',
    placeholder: '例：直白交代事实和数字，少用口号',
    'aria-label': '文案语气偏好',
  });

  const makeTraitBlock = (label, items, key) => {
    const addInput = el('input', {
      type: 'text',
      className: 'text-input',
      placeholder: key === 'liked_traits' ? '添加喜欢的习惯…' : '添加讨厌的套路…',
      'aria-label': label,
    });
    const addTrait = () => {
      const v = addInput.value.trim();
      if (!v) return;
      addInput.value = '';
      saveProfilePatch({ [key]: Array.from(new Set([...(items || []), v])) });
    };
    addInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        addTrait();
      }
    });
    return el(
      'div',
      { className: 'field-group' },
      el('span', { className: 'field-label', textContent: label }),
      el(
        'div',
        { className: 'chip-list' },
        (items || []).length
          ? (items || []).map((t) =>
              el(
                'span',
                { className: 'chip' },
                t,
                el('button', {
                  type: 'button',
                  className: 'chip-remove',
                  textContent: '×',
                  'aria-label': `移除 ${t}`,
                  onClick: () => saveProfilePatch({ [key]: (items || []).filter((x) => x !== t) }),
                }),
              ),
            )
          : el('span', { className: 'muted-note', textContent: '暂未记录' }),
      ),
      el('div', { className: 'row-inline' }, addInput, el('button', { type: 'button', className: 'btn btn-quiet', textContent: '添加', onClick: addTrait })),
    );
  };

  return el(
    'div',
    { className: 'panel-block' },
    el(
      'div',
      { className: 'field-grid two-col' },
      el(
        'div',
        { className: 'field-group' },
        el('span', { className: 'field-label', textContent: '默认基调（工具类仍优先克制）' }),
        el(
          'div',
          { className: 'segmented' },
          [['standard', '稳妥 (standard)'], ['creative', '惊喜 (creative)']].map(([val, lbl]) =>
            el('button', {
              type: 'button',
              className: `seg-btn ${profile.default_mode === val ? 'active' : ''}`,
              textContent: lbl,
              onClick: () => saveProfilePatch({ default_mode: val }),
            }),
          ),
        ),
      ),
      el(
        'div',
        { className: 'field-group' },
        el('span', { className: 'field-label', textContent: '画面留白密度' }),
        el(
          'div',
          { className: 'segmented' },
          [['airy', '留白充裕'], ['balanced', '均衡适中'], ['dense', '信息紧凑']].map(([val, lbl]) =>
            el('button', {
              type: 'button',
              className: `seg-btn ${profile.whitespace_pref === val ? 'active' : ''}`,
              textContent: lbl,
              onClick: () => saveProfilePatch({ whitespace_pref: val }),
            }),
          ),
        ),
      ),
    ),
    el(
      'div',
      { className: 'field-group', style: 'margin-top: 10px;' },
      el('span', { className: 'field-label', textContent: '界面文案语气' }),
      el(
        'div',
        { className: 'row-inline' },
        voiceInput,
        el('button', {
          type: 'button',
          className: 'btn btn-primary btn-quiet',
          textContent: '保存语气',
          onClick: () => saveProfilePatch({ copy_voice: voiceInput.value }),
        }),
      ),
    ),
    el(
      'div',
      { className: 'field-grid two-col', style: 'margin-top: 10px;' },
      makeTraitBlock('偏好的视觉习惯', profile.liked_traits, 'liked_traits'),
      makeTraitBlock('讨厌的套路（忌口）', profile.disliked_traits, 'disliked_traits'),
    ),
  );
}

function buildPackActions(pack) {
  const wsPath = currentState.project?.workspace_path || '';
  const acts = [];

  if (pack.has_specimen || pack.has_design) {
    acts.push(
      el('button', {
        type: 'button',
        className: 'btn btn-quiet',
        textContent: '查看标本与规范',
        onClick: async () => {
          const res = await callServer('app_get_pack_detail', { pack_id: pack.id, source: pack.source });
          if (res) {
            detailModalPack = { pack, design_md: res.design_md || '', specimen_html: res.specimen_html || '' };
            renderTasteTab();
          }
        },
      }),
    );
  }

  if (hostCaps?.updateModelContext) {
    acts.push(
      el('button', {
        type: 'button',
        className: 'btn btn-primary btn-quiet',
        textContent: '带入本轮对话',
        onClick: async () => {
          try {
            await app.updateModelContext({
              content: [{
                type: 'text',
                text: `用户在 MAUS Studio 选中了风格档案 "${pack.name}" (${pack.id}, source=${pack.source}, mode=${pack.mode}, archetype=${pack.layout_archetype || 'default'}, tags=${JSON.stringify(pack.tags || {})})。摘要：${pack.plain_summary || ''}`,
              }],
            });
            showBanner(`已把「${pack.name}」设为待发送参考。`, 'info');
          } catch (err) {
            showBanner(`无法带入对话：${err?.message || String(err)}`, 'error');
          }
        },
      }),
    );
  }

  acts.push(
    el('button', {
      type: 'button',
      className: 'btn btn-quiet',
      textContent: '导出',
      onClick: async () => {
        const res = await callServer('app_export_pack_bundle', { pack_id: pack.id, source: pack.source });
        if (res?.bundle_json) {
          exportedPackId = pack.id;
          exportedBundleText = res.bundle_json;
          renderTasteTab();
        }
      },
    }),
  );

  if (pack.source === 'personal') {
    const confirming = pendingDeleteId === pack.id;
    acts.push(
      el('button', {
        type: 'button',
        className: 'btn btn-danger btn-quiet',
        textContent: confirming ? '确认删除' : '删除',
        onClick: async () => {
          if (!confirming) {
            pendingDeleteId = pack.id;
            renderTasteTab();
            return;
          }
          pendingDeleteId = '';
          selectedPackIds.delete(pack.id);
          await callServer('app_delete_personal_pack', { pack_id: pack.id, workspace_path: wsPath });
        },
      }),
    );
  }

  return acts;
}

function buildPackSelectToggle(pack) {
  const checked = selectedPackIds.has(pack.id);
  return el(
    'label',
    { style: 'display:inline-flex; align-items:center; gap:5px; font-size:12px; cursor:pointer;' },
    el('input', {
      type: 'checkbox',
      checked,
      onChange: (ev) => {
        if (ev.target.checked) selectedPackIds.add(pack.id);
        else selectedPackIds.delete(pack.id);
        renderTasteTab();
      },
    }),
    '加入抽卡',
  );
}

function buildPackTags(pack) {
  const cats = (pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c);
  const notFor = (pack.not_for || []).slice(0, 2);
  return el(
    'div',
    { style: 'display:flex; flex-wrap:wrap; gap:4px; margin-top:4px;' },
    el('span', { className: 'tag-pill', textContent: pack.source === 'personal' ? '个人档案' : '内置' }),
    cats.map((c) => el('span', { className: 'tag-pill', textContent: c })),
    pack.has_specimen ? el('span', { className: 'tag-pill', textContent: '含活标本' }) : null,
    notFor.length ? el('span', { className: 'tag-pill is-warn', textContent: `不适：${notFor.join(' / ')}` }) : null,
    pack.contrast_ok === false ? el('span', { className: 'tag-pill is-danger', textContent: '对比度偏低' }) : null,
  );
}

function renderCompassSvg(packs) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 280 180');
  svg.setAttribute('style', 'width:100%; height:auto; display:block; background:var(--bg-secondary); border:1px solid var(--border-primary);');
  const mk = (t, a) => {
    const n = document.createElementNS(ns, t);
    for (const [k, v] of Object.entries(a)) n.setAttribute(k, String(v));
    return n;
  };
  svg.appendChild(mk('line', { x1: 140, y1: 14, x2: 140, y2: 166, stroke: 'currentColor', 'stroke-opacity': 0.25, 'stroke-dasharray': '3 3' }));
  svg.appendChild(mk('line', { x1: 16, y1: 90, x2: 264, y2: 90, stroke: 'currentColor', 'stroke-opacity': 0.25, 'stroke-dasharray': '3 3' }));
  [[140, 11, '留白', 'middle'], [140, 176, '紧凑', 'middle'], [10, 86, '秩序', 'start'], [270, 86, '惊喜', 'end']].forEach(([x, y, txt, anc]) => {
    const t = mk('text', { x, y, 'text-anchor': anc, 'font-size': 9, 'font-family': 'monospace', fill: 'currentColor', opacity: 0.72 });
    t.textContent = txt;
    svg.appendChild(t);
  });
  const placed = [];
  packs.forEach((p, idx) => {
    const variance = p.dials?.variance ?? (p.mode === 'creative' ? 8 : 4);
    const density = p.dials?.density ?? 5;
    const cx = Math.round(32 + (variance / 10) * 216);
    const cy = Math.round(24 + (density / 10) * 130);
    const sel = atelierFocusedId === p.id;
    let labelDy = cy > 130 ? -10 : 14;
    if (placed.some((pt) => Math.abs(pt.cx - cx) < 48 && Math.abs(pt.cy - cy) < 22)) {
      labelDy = labelDy > 0 ? -11 : 15;
    }
    placed.push({ cx, cy });
    const g = mk('g', { style: 'cursor:pointer;' });
    g.appendChild(mk('circle', { cx, cy, r: 16, fill: 'transparent' }));
    g.appendChild(mk('circle', { cx, cy, r: sel ? 7 : 5, fill: sel ? 'var(--accent)' : 'var(--surface)', stroke: 'var(--text-primary)', 'stroke-width': sel ? 2 : 1.5 }));
    const shortName = p.name.length > 16 ? `${p.name.slice(0, 15)}…` : p.name;
    const anchor = cx > 215 ? 'end' : (cx < 65 ? 'start' : 'middle');
    const lblX = cx > 215 ? cx + 8 : (cx < 65 ? cx - 8 : cx);
    const lbl = mk('text', {
      x: lblX, y: cy + labelDy, 'text-anchor': anchor, 'font-size': 8.5,
      'font-weight': sel ? 800 : 600, fill: 'currentColor', 'pointer-events': 'none',
    });
    lbl.textContent = `${String(idx + 1).padStart(2, '0')} ${shortName}`;
    g.appendChild(lbl);
    g.addEventListener('click', () => {
      atelierFocusedId = p.id;
      renderTasteTab();
    });
    svg.appendChild(g);
  });
  return svg;
}

function buildDrawers(wsPath) {
  const out = [];
  if (showImportDrawer) {
    const ta = el('textarea', { className: 'textarea-input', placeholder: '粘贴 {"schema": "ui-pack-bundle-1", ...} 风格包 JSON', 'aria-label': '风格包 JSON 内容' });
    out.push(
      el(
        'div',
        { className: 'panel-block' },
        el('span', { className: 'field-label', textContent: '导入便携风格档案包（支持含 DESIGN.md 与纯静态标本）' }),
        ta,
        el(
          'div',
          { className: 'row-inline', style: 'margin-top:8px;' },
          el('button', {
            type: 'button',
            className: 'btn btn-primary btn-quiet',
            textContent: '确认导入',
            onClick: async () => {
              const res = await callServer('app_import_pack_bundle', { bundle_json: ta.value, workspace_path: wsPath });
              if (res && res.ok !== false) {
                showImportDrawer = false;
                showBanner(res.contrast_issues?.length ? `已导入，对比度偏低：${res.contrast_issues[0]}` : `已导入风格档案 ${res.pack_id}。`, res.contrast_issues?.length ? 'warn' : 'info');
                renderTasteTab();
              }
            },
          }),
          el('button', { type: 'button', className: 'btn btn-quiet', textContent: '取消', onClick: () => { showImportDrawer = false; renderTasteTab(); } }),
        ),
      ),
    );
  }
  if (exportedBundleText) {
    out.push(
      el(
        'div',
        { className: 'panel-block' },
        el(
          'div',
          { className: 'row-inline', style: 'justify-content:space-between; margin-bottom:6px;' },
          el('span', { className: 'field-label', textContent: `导出包：${exportedPackId}` }),
          el(
            'div',
            { className: 'row-inline' },
            el('button', {
              type: 'button',
              className: 'btn btn-quiet',
              textContent: '复制 JSON',
              onClick: async () => {
                try {
                  await navigator.clipboard.writeText(exportedBundleText);
                  showBanner('已复制到剪贴板。', 'info');
                } catch {
                  showBanner('剪贴板不可用，请全选复制。', 'warn');
                }
              },
            }),
            el('button', { type: 'button', className: 'btn btn-quiet', textContent: '关闭', onClick: () => { exportedBundleText = ''; exportedPackId = ''; renderTasteTab(); } }),
          ),
        ),
        el('textarea', { className: 'textarea-input', readonly: true, textContent: exportedBundleText }),
      ),
    );
  }
  if (detailModalPack) {
    out.push(
      el(
        'div',
        { className: 'panel-block' },
        el(
          'div',
          { className: 'row-inline', style: 'justify-content:space-between; margin-bottom:8px;' },
          el('strong', { textContent: `档案详情：${detailModalPack.pack.name}` }),
          el('button', { type: 'button', className: 'btn btn-quiet', textContent: '收起详情', onClick: () => { detailModalPack = null; renderTasteTab(); } }),
        ),
        detailModalPack.specimen_html
          ? el('iframe', { className: 'specimen-frame', sandbox: '', title: `${detailModalPack.pack.name} 标本`, srcdoc: detailModalPack.specimen_html })
          : el('p', { className: 'muted-note', textContent: '此档案暂未附带 specimen.html 活页标本。' }),
        detailModalPack.design_md
          ? el('pre', { style: 'margin:10px 0 0; padding:10px; background:var(--bg-secondary); border:1px solid var(--border-primary); white-space:pre-wrap; font-family:var(--font-mono); font-size:11px;', textContent: detailModalPack.design_md })
          : null,
      ),
    );
  }
  return out;
}

function buildMultiDraftLauncher(packs) {
  const selectedNames = packs.filter((p) => selectedPackIds.has(p.id)).map((p) => p.name);
  const titleStrong = el('strong', { style: 'font-size:13px;', textContent: `抽卡探索（已勾 ${selectedNames.length} 套风格 · 本次生成 ${draftCount} 套初稿）` });
  const subNote = el('span', {
    className: 'muted-note',
    style: draftCount > 10 ? 'color:var(--warning-text);' : '',
    textContent: draftCount > 10
      ? '提示：超过 10 套边际收益会明显下降，若用量充足仍可继续。'
      : (selectedNames.length ? `种子：${selectedNames.join('、')}` : '请勾选至少 1 套风格，或直接让助手结合品类推荐。'),
  });
  let genBtn = null;

  const syncCountDisplay = (n) => {
    draftCount = n;
    titleStrong.textContent = `抽卡探索（已勾 ${selectedNames.length} 套风格 · 本次生成 ${draftCount} 套初稿）`;
    if (draftCount > 10) {
      subNote.style.color = 'var(--warning-text)';
      subNote.textContent = '提示：超过 10 套边际收益会明显下降，若用量充足仍可继续。';
    } else {
      subNote.style.color = '';
      subNote.textContent = selectedNames.length ? `种子：${selectedNames.join('、')}` : '请勾选至少 1 套风格，或直接让助手结合品类推荐。';
    }
    if (genBtn) genBtn.textContent = `用已选风格生成 ${draftCount} 套初稿`;
  };

  const customCountInput = el('input', {
    type: 'number',
    className: 'text-input',
    min: '1',
    max: '20',
    value: String(draftCount),
    style: 'width: 72px; min-height: 30px;',
    'aria-label': '自定义抽卡数量',
    onInput: (e) => {
      const n = Number.parseInt(e.target.value, 10);
      if (Number.isFinite(n) && n >= 1 && n <= 20) syncCountDisplay(n);
    },
    onChange: () => renderTasteTab(),
  });

  if (hostCaps?.message) {
    genBtn = el('button', {
      type: 'button',
      className: 'btn btn-primary btn-quiet',
      textContent: `用已选风格生成 ${draftCount} 套初稿`,
      onClick: async () => {
        const ids = Array.from(selectedPackIds);
        const catLabel = CATEGORY_LABELS[categoryFilter] || categoryFilter;
        const prompt = `请按 MAUS 前端规程，基于当前品类「${catLabel}」，使用已选风格 [${ids.join(', ')}]，各自独立隔离生成 ${draftCount} 套初稿，并用 ui_artboard.py --drafts-dir 汇总成可圈选批注的对比页。`;
        try {
          await app.sendMessage({ role: 'user', content: [{ type: 'text', text: prompt }] });
          showBanner('已把多套初稿生成请求发给当前对话。', 'info');
        } catch (err) {
          showBanner(`发送失败：${err?.message || String(err)}`, 'error');
        }
      },
    });
  }

  return el(
    'div',
    { className: 'launcher-bar' },
    el('div', { style: 'display:flex; flex-direction:column; gap:2px;' }, titleStrong, subNote),
    el(
      'div',
      { className: 'row-inline' },
      [3, 5].map((n) =>
        el('button', {
          type: 'button',
          className: `pill-btn ${draftCount === n ? 'active' : ''}`,
          textContent: `${n} 套`,
          onClick: () => {
            draftCount = n;
            renderTasteTab();
          },
        }),
      ),
      customCountInput,
      genBtn,
    ),
  );
}

function renderTasteTab() {
  const container = dom.panels.taste;
  container.replaceChildren();
  const profile = currentState.taste_profile || {};
  const skin = profile.studio_skin || 'editorial';
  const allPacks = currentState.packs || [];
  const filteredPacks = allPacks.filter((p) => categoryFilter === 'all' || (p.tags?.category || []).includes(categoryFilter));
  const wsPath = currentState.project?.workspace_path || '';

  const toolbar = el(
    'div',
    { className: 'toolbar-row' },
    el(
      'div',
      { className: 'filter-pills', role: 'group', 'aria-label': '按产品品类筛选风格' },
      Object.entries(CATEGORY_LABELS).map(([k, label]) =>
        el('button', {
          type: 'button',
          className: `pill-btn ${categoryFilter === k ? 'active' : ''}`,
          textContent: label,
          onClick: () => {
            categoryFilter = k;
            renderTasteTab();
          },
        }),
      ),
    ),
    el(
      'div',
      { className: 'row-inline' },
      el('button', {
        type: 'button',
        className: 'pill-btn',
        textContent: packPreviewTheme === 'light' ? '色板：浅色' : '色板：深色',
        onClick: () => {
          packPreviewTheme = packPreviewTheme === 'light' ? 'dark' : 'light';
          renderTasteTab();
        },
      }),
      el('button', {
        type: 'button',
        className: 'btn btn-quiet',
        textContent: showImportDrawer ? '收起导入' : '导入风格包',
        onClick: () => {
          showImportDrawer = !showImportDrawer;
          renderTasteTab();
        },
      }),
    ),
  );

  const drawers = buildDrawers(wsPath);
  const launcher = buildMultiDraftLauncher(allPacks);

  if (skin === 'workbench') {
    const rail = el(
      'aside',
      { className: 'wb-rail' },
      el('strong', { style: 'font-size:12px; letter-spacing:0.03em;', textContent: 'CALIBRATION // 个人基准' }),
      el(
        'div',
        { className: 'segmented' },
        [['standard', '稳妥'], ['creative', '惊喜']].map(([m, l]) =>
          el('button', { type: 'button', className: `seg-btn ${profile.default_mode === m ? 'active' : ''}`, textContent: l, onClick: () => saveProfilePatch({ default_mode: m }) }),
        ),
      ),
      el(
        'div',
        { className: 'segmented' },
        [['airy', '留白'], ['balanced', '均衡'], ['dense', '紧凑']].map(([w, l]) =>
          el('button', { type: 'button', className: `seg-btn ${profile.whitespace_pref === w ? 'active' : ''}`, textContent: l, onClick: () => saveProfilePatch({ whitespace_pref: w }) }),
        ),
      ),
      el('p', { className: 'muted-note', textContent: `语气：${profile.copy_voice || '直白简洁'}` }),
      el('button', { type: 'button', className: 'link-btn', style: 'text-align:left;', textContent: tasteDrawerOpen ? '收起偏好细节' : '展开修改偏好词条', onClick: () => { tasteDrawerOpen = !tasteDrawerOpen; renderTasteTab(); } }),
    );

    const grid = el(
      'div',
      { className: 'wb-grid' },
      filteredPacks.map((pack, idx) => {
        const dens = pack.dials?.density ?? 5;
        const vari = pack.dials?.variance ?? 5;
        const meter = (v) => el('span', { className: 'meter-bars' }, Array.from({ length: 10 }, (_, i) => el('i', { className: i < v ? 'on' : '' })));
        return el(
          'article',
          { className: 'wb-card' },
          el(
            'div',
            {},
            el('div', { className: 'row-inline', style: 'justify-content:space-between; margin-bottom:6px;' }, el('strong', { textContent: `${String(idx + 1).padStart(2, '0')} ${pack.name}` }), buildPackSelectToggle(pack)),
            miniWireframe(pack),
            buildPackTags(pack),
            el('div', { className: 'meter-row', style: 'margin-top:6px;' }, el('span', { textContent: `密度 ${dens}/10` }), meter(dens)),
            el('div', { className: 'meter-row' }, el('span', { textContent: `张力 ${vari}/10` }), meter(vari)),
          ),
          el('div', { className: 'row-inline' }, buildPackActions(pack)),
        );
      }),
    );

    container.append(
      ...[toolbar, ...drawers, tasteDrawerOpen ? buildTasteEditorContent() : null, el('div', { className: 'wb-shell' }, rail, el('div', { style: 'min-width:0;' }, grid, launcher))].filter(Boolean),
    );
    return;
  }

  if (skin === 'atelier') {
    const listSource = filteredPacks.length ? filteredPacks : allPacks;
    if (!listSource.some((p) => p.id === atelierFocusedId) && listSource.length) {
      atelierFocusedId = listSource[0].id;
    }
    const activePack = listSource.find((p) => p.id === atelierFocusedId) || listSource[0];
    const foldBar = el(
      'div',
      { className: 'fold-strip' },
      el('span', {}, '默认基线：', el('strong', { textContent: `${profile.default_mode === 'creative' ? '惊喜' : '稳妥'} · ${profile.whitespace_pref}` })),
      el('button', { type: 'button', className: 'link-btn', textContent: tasteDrawerOpen ? '收起偏好编辑器' : '展开修改偏好', onClick: () => { tasteDrawerOpen = !tasteDrawerOpen; renderTasteTab(); } }),
    );
    const stage = activePack
      ? el(
          'div',
          { className: 'atelier-stage' },
          el(
            'div',
            { className: 'atelier-box' },
            el('div', { className: 'row-inline', style: 'justify-content:space-between; font-family:var(--font-mono); font-size:11px;' }, el('span', { textContent: 'TASTE COMPASS // 点选罗盘切换' }), el('span', { textContent: `${listSource.length} PACKS` })),
            renderCompassSvg(listSource),
          ),
          el(
            'article',
            { className: 'atelier-spotlight' },
            el(
              'div',
              {},
              el('div', { className: 'row-inline', style: 'justify-content:space-between; margin-bottom:6px;' }, el('strong', { style: 'font-size:16px;', textContent: activePack.name }), buildPackSelectToggle(activePack)),
              miniWireframe(activePack),
              el('p', { className: 'muted-note', style: 'margin-top:8px;', textContent: activePack.plain_summary || activePack.color_rationale || '' }),
              buildPackTags(activePack),
            ),
            el('div', { className: 'row-inline' }, buildPackActions(activePack)),
          ),
        )
      : el('p', { className: 'muted-note', textContent: '当前品类暂无匹配风格。' });

    const strip = el(
      'div',
      { className: 'filter-pills', style: 'margin-top:12px;' },
      listSource.map((p, idx) =>
        el('button', {
          type: 'button',
          className: `pill-btn ${p.id === atelierFocusedId ? 'active' : ''}`,
          textContent: `${String(idx + 1).padStart(2, '0')} ${p.name}`,
          onClick: () => {
            atelierFocusedId = p.id;
            renderTasteTab();
          },
        }),
      ),
    );

    container.append(...[foldBar, tasteDrawerOpen ? buildTasteEditorContent() : null, toolbar, ...drawers, stage, strip, launcher].filter(Boolean));
    return;
  }

  // Default skin: editorial
  const foldBar = el(
    'div',
    { className: 'fold-strip' },
    el('span', {}, '默认品味：', el('strong', { textContent: `${profile.default_mode === 'creative' ? '惊喜优先' : '稳妥克制'} · ${profile.whitespace_pref}` }), ` · ${(profile.liked_traits || []).length} 项偏好 / ${(profile.disliked_traits || []).length} 项忌口`),
    el('button', { type: 'button', className: 'link-btn', textContent: tasteDrawerOpen ? '收起偏好编辑器' : '展开修改偏好', onClick: () => { tasteDrawerOpen = !tasteDrawerOpen; renderTasteTab(); } }),
  );

  const catalog = el(
    'div',
    { className: 'pack-catalog' },
    filteredPacks.length
      ? filteredPacks.map((pack, idx) =>
          el(
            'article',
            { className: 'pack-row' },
            miniWireframe(pack),
            el(
              'div',
              {},
              el(
                'div',
                { className: 'row-inline', style: 'justify-content:space-between;' },
                el('strong', { style: 'font-family:var(--font-display); font-size:15px;', textContent: `${String(idx + 1).padStart(2, '0')} · ${pack.name}` }),
                buildPackSelectToggle(pack),
              ),
              el('p', { className: 'muted-note', style: 'margin:4px 0;', textContent: pack.plain_summary || pack.color_rationale || '自定义风格档案' }),
              buildPackTags(pack),
              el('div', { className: 'row-inline', style: 'margin-top:8px;' }, buildPackActions(pack)),
            ),
          ),
        )
      : el('p', { className: 'muted-note', style: 'padding:16px 0;', textContent: '该分类下暂无档案，可点“全部”或导入参考档案。' }),
  );

  container.append(...[foldBar, tasteDrawerOpen ? buildTasteEditorContent() : null, toolbar, ...drawers, catalog, launcher].filter(Boolean));
}

function renderPrefsTab() {
  const container = dom.panels.prefs;
  container.replaceChildren();
  const prefs = currentState.prefs || {};
  const wsPath = currentState.project?.workspace_path || '';

  const savePrefs = async (patch) => {
    const prev = structuredClone(currentState);
    const next = {
      report: patch.report ?? prefs.report ?? 'plain',
      ask: patch.ask ?? prefs.ask ?? 'brief',
      lang: patch.lang !== undefined ? patch.lang : (prefs.lang_auto ? 'auto' : (prefs.lang || 'auto')),
      workspace_path: wsPath,
    };
    currentState.prefs = { ...prefs, ...next, lang_auto: false };
    renderPrefsTab();
    const res = await callServer('app_save_prefs', next);
    if (!res) {
      currentState = prev;
      renderPrefsTab();
    }
  };

  const customLangInput = el('input', {
    type: 'text',
    className: 'text-input',
    value: draftCustomLang,
    placeholder: '如 zh、zh-CN、en（留空为自动识别）',
    'aria-label': '自定义语言代码',
    onInput: (e) => { draftCustomLang = e.target.value; },
  });

  container.appendChild(
    el(
      'div',
      { className: 'panel-block' },
      el('h2', { style: 'margin:0 0 4px; font-size:15px;', textContent: '通用沟通偏好' }),
      el('p', { className: 'muted-note', style: 'margin-bottom:12px;', textContent: '跨项目保存你在对话里的汇报深度、提问节奏与回复语言。' }),
      el(
        'div',
        { className: 'field-group', style: 'margin-bottom:12px;' },
        el('span', { className: 'field-label', textContent: '汇报说话方式' }),
        el(
          'div',
          { className: 'segmented' },
          [['plain', '大白话（推荐）'], ['balanced', '均衡说明'], ['technical', '技术细节']].map(([val, label]) =>
            el('button', { type: 'button', className: `seg-btn ${prefs.report === val ? 'active' : ''}`, textContent: label, onClick: () => savePrefs({ report: val }) }),
          ),
        ),
      ),
      el(
        'div',
        { className: 'field-group', style: 'margin-bottom:12px;' },
        el('span', { className: 'field-label', textContent: '开工前提问风格' }),
        el(
          'div',
          { className: 'segmented' },
          [['brief', '精简开局（先做再微调）'], ['thorough', '一次问透（先对齐细节）']].map(([val, label]) =>
            el('button', { type: 'button', className: `seg-btn ${prefs.ask === val ? 'active' : ''}`, textContent: label, onClick: () => savePrefs({ ask: val }) }),
          ),
        ),
      ),
      el(
        'div',
        { className: 'field-group', style: 'margin-bottom:10px;' },
        el('span', { className: 'field-label', textContent: '回复语言' }),
        el(
          'div',
          { className: 'segmented' },
          [
            ['auto', prefs.lang_auto ? `自动识别 (${prefs.lang || 'auto'})` : '自动识别'],
            ['zh', '简体中文 (zh)'],
            ['en', 'English (en)'],
          ].map(([val, label]) => {
            const isActive = val === 'auto' ? (!prefs.lang || prefs.lang_auto) : (!prefs.lang_auto && prefs.lang === val);
            return el('button', { type: 'button', className: `seg-btn ${isActive ? 'active' : ''}`, textContent: label, onClick: () => savePrefs({ lang: val }) });
          }),
        ),
        el(
          'div',
          { className: 'row-inline', style: 'margin-top:6px;' },
          customLangInput,
          el('button', { type: 'button', className: 'btn btn-quiet', textContent: '应用语言代码', onClick: () => savePrefs({ lang: customLangInput.value.trim() || 'auto' }) }),
        ),
      ),
      el('p', { className: 'muted-note', textContent: '说明：像“我去睡了，按你推荐的推进”这类单次会话指令只在本轮生效，不会写入配置。' }),
    ),
  );
}

function renderProjectTab() {
  const container = dom.panels.project;
  container.replaceChildren();
  const proj = currentState.project || {};

  const wsInput = el('input', {
    type: 'text',
    className: 'text-input',
    value: proj.workspace_path || '',
    placeholder: '输入项目根目录绝对路径（如 /Users/.../my-app）',
    'aria-label': '项目工作区路径',
  });
  const loadWorkspace = () => callServer('app_get_state', { workspace_path: wsInput.value.trim() });
  wsInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      loadWorkspace();
    }
  });

  container.appendChild(
    el(
      'div',
      { className: 'panel-block' },
      el('div', { className: 'row-inline', style: 'justify-content:space-between; margin-bottom:8px;' }, el('strong', { textContent: '当前项目检查配置' }), el('span', { className: 'tag-pill', textContent: proj.package_label || '未加载' })),
      el('div', { className: 'row-inline' }, wsInput, el('button', { type: 'button', className: 'btn btn-primary btn-quiet', textContent: '读取项目', onClick: loadWorkspace })),
      proj.error ? el('p', { className: 'muted-note', style: 'margin-top:8px; color:var(--danger-text);', textContent: proj.error }) : null,
    ),
  );

  if (!proj.loaded) return;

  const mods = proj.modules || [];
  const hasPrefix = (prefix) => mods.some((m) => m === prefix || m.startsWith(`${prefix}:`));
  const hasExact = (m) => mods.includes(m);
  const disabled = !proj.editable;

  if (proj.sealed) {
    container.appendChild(
      el('div', { className: 'alert-banner is-warn', style: 'margin-top:10px;', textContent: `已锁定为只读视图（原因：${proj.seal_reason || '严格防篡改保护'}）。如需增减模块，请让助手在对话中按规程解锁重签。` }),
    );
  } else if (!proj.profile_exists) {
    container.appendChild(
      el('div', { className: 'alert-banner is-warn', style: 'margin-top:10px;', textContent: '该项目尚未写入配置，可在下方让助手协助开局定档。' }),
    );
  }

  const toggleModule = (module, enabled) => callServer('app_toggle_project_module', { workspace_path: proj.workspace_path, module, enabled });
  const secLevel = hasExact('security:full') ? 'security:full' : hasExact('security:light') ? 'security:light' : 'none';

  const modBlock = el(
    'div',
    { className: 'panel-block' },
    el('strong', { textContent: '安全功能开关（仅标准档未锁定项目可改）' }),
    el(
      'div',
      { className: 'toggle-row' },
      el('div', {}, el('strong', { textContent: '前端设计工作流与视觉门禁' }), el('p', { className: 'muted-note', textContent: '含品类标签选风、画板定调、对比度与静态安全拦截。' })),
      el('div', { className: 'segmented' }, [[true, '开启'], [false, '关闭']].map(([f, l]) => el('button', { type: 'button', disabled, className: `seg-btn ${hasPrefix('ui') === f ? 'active' : ''}`, textContent: l, onClick: () => toggleModule('ui', f) }))),
    ),
    el(
      'div',
      { className: 'toggle-row' },
      el('div', {}, el('strong', { textContent: 'AI 提示词与说明文档检查' }), el('p', { className: 'muted-note', textContent: '看管技能书与提示词行数、禁止词与跨端写法。' })),
      el('div', { className: 'segmented' }, [[true, '开启'], [false, '关闭']].map(([f, l]) => el('button', { type: 'button', disabled, className: `seg-btn ${hasPrefix('prompt') === f ? 'active' : ''}`, textContent: l, onClick: () => toggleModule('prompt', f) }))),
    ),
    el(
      'div',
      { className: 'toggle-row' },
      el('div', {}, el('strong', { textContent: '安全风险扫描' }), el('p', { className: 'muted-note', textContent: '密钥与权限检查等级。' })),
      el(
        'div',
        { className: 'segmented' },
        [['none', '关闭'], ['security:light', '基础版'], ['security:full', '完整防线']].map(([lvl, l]) =>
          el('button', {
            type: 'button',
            disabled,
            className: `seg-btn ${secLevel === lvl ? 'active' : ''}`,
            textContent: l,
            onClick: () => {
              if (lvl === 'none') {
                if (secLevel !== 'none') toggleModule(secLevel, false);
              } else {
                toggleModule(lvl, true);
              }
            },
          }),
        ),
      ),
    ),
  );

  if (hostCaps?.message) {
    modBlock.appendChild(
      el(
        'div',
        { className: 'row-inline', style: 'margin-top:10px;' },
        el('button', {
          type: 'button',
          className: 'btn btn-primary btn-quiet',
          textContent: proj.profile_exists ? '让助手帮我调整或重签项目配置' : '让助手帮我初始化项目配置',
          onClick: async () => {
            const actionText = proj.profile_exists
              ? `请帮我检查并调整项目 ${proj.workspace_path} 的 MAUS 配置。`
              : `请使用 MakeAUsefulSlop 为项目 ${proj.workspace_path} 运行开局定档并初始化防护配置。`;
            try {
              await app.sendMessage({ role: 'user', content: [{ type: 'text', text: actionText }] });
              showBanner('已向当前对话发送请求。', 'info');
            } catch (err) {
              showBanner(`发送失败：${err?.message || String(err)}`, 'error');
            }
          },
        }),
      ),
    );
  }
  container.appendChild(modBlock);

  const fp = proj.frontend_pack || {};
  container.appendChild(
    el(
      'div',
      { className: 'panel-block' },
      el('div', { className: 'row-inline', style: 'justify-content:space-between; margin-bottom:8px;' }, el('strong', { textContent: '项目前端视觉契约' }), el('span', { className: 'tag-pill', textContent: fp.present ? '已定调' : '暂未生成' })),
      fp.present
        ? el('div', { className: 'kv-list' }, Object.entries(fp.sections || {}).map(([k, v]) => el('div', { className: 'kv-item' }, el('span', { className: 'kv-key', textContent: k }), el('span', { textContent: v }))))
        : el('p', { className: 'muted-note', textContent: '尚未发现 docs/spec/03-frontend-pack.md。' }),
    ),
  );
}

function switchTab(nextTab) {
  activeTab = nextTab;
  dom.tabButtons.forEach((btn) => {
    const isSelected = btn.dataset.tab === nextTab;
    btn.classList.toggle('active', isSelected);
    btn.setAttribute('aria-selected', isSelected ? 'true' : 'false');
  });
  Object.entries(dom.panels).forEach(([k, panel]) => {
    panel.classList.toggle('active', k === nextTab);
    panel.classList.toggle('hidden', k !== nextTab);
  });
}

function renderAll() {
  if (currentState.title) dom.title.textContent = currentState.title;
  if (currentState.version) dom.version.textContent = currentState.version;
  applySkin(currentState.taste_profile?.studio_skin || 'editorial');
  renderTasteTab();
  renderPrefsTab();
  renderProjectTab();
}

dom.tabButtons.forEach((btn) => btn.addEventListener('click', () => switchTab(btn.dataset.tab)));
dom.skinBtns.forEach((btn) => btn.addEventListener('click', () => saveProfilePatch({ studio_skin: btn.dataset.skin })));

async function boot() {
  if (isStandalone) {
    applyDocumentTheme('light');
    dom.standaloneThemeBtn.classList.remove('hidden');
    dom.standaloneThemeBtn.addEventListener('click', () => {
      const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyDocumentTheme(next);
    });
    setStatus('独立预览', 'idle');
    renderAll();
    return;
  }

  app.ontoolinput = () => setStatus('正在加载…', 'saving');
  app.ontoolresult = (result) => {
    receivedToolResult = true;
    setStatus('已同步', 'idle');
    if (result?.structuredContent) applyState(result.structuredContent);
  };
  app.ontoolcancelled = () => setStatus('已取消', 'idle');
  app.onhostcontextchanged = (ctx) => {
    if (ctx?.theme) applyDocumentTheme(ctx.theme);
    if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
  };

  try {
    await app.connect();
    const ctx = app.getHostContext();
    if (ctx?.theme) applyDocumentTheme(ctx.theme);
    if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
    hostCaps = app.getHostCapabilities() || {};
    renderAll();
    setTimeout(async () => {
      if (!receivedToolResult) await callServer('app_get_state', {});
    }, 250);
  } catch (err) {
    setStatus('握手失败', 'error');
    showBanner(`MCP App 初始化失败：${err?.message || String(err)}`, 'error');
    renderAll();
  }
}

boot();
