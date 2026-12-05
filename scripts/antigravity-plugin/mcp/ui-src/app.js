import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from '@modelcontextprotocol/ext-apps/app-with-deps';

const SAFE_COLOR_RE = /^(#[0-9a-fA-F]{3,8}|rgba?\([0-9., %]+\))$/;

const STANDALONE_PREVIEW_STATE = {
  version: '0.8.0-beta',
  title: 'MAUS Studio (独立预览)',
  prefs: { report: 'plain', ask: 'brief', lang: 'zh', lang_auto: false, updated_at: '2026-12-05' },
  taste_profile: {
    schema: 'ui-taste-1',
    default_mode: 'standard',
    whitespace_pref: 'balanced',
    liked_traits: ['单栏清爽阅读感', '克制点缀色'],
    disliked_traits: ['营销口号腔', '四宫格假大空卡片'],
    copy_voice: '直接说事实和数字，少用感叹号与夸张修辞',
    updated_at: '2026-12-05',
  },
  packs: [
    {
      id: 'editorial-paper',
      name: 'Editorial Paper',
      mode: 'standard',
      source: 'builtin',
      layout_archetype: 'single-column-ledger',
      plain_summary: '偏纸张阅读感的单栏记录页，适合账本、日记和日常工具。',
      color_rationale: '暖米色纸底降低长看疲劳，朱红只留给核心确认按钮。',
      copy_voice: '像记账本一样直白交代动作与金额，不写口号。',
      contrast_ok: true,
      contrast_issues: [],
      tokens: {
        light: {
          '--ui-bg': '#f7f3eb',
          '--ui-surface': '#fffdf8',
          '--ui-surface-muted': '#efe8da',
          '--ui-text': '#1c1917',
          '--ui-accent': '#9f2d20',
          '--ui-accent-contrast': '#fffdf8',
        },
        dark: {
          '--ui-bg': '#171513',
          '--ui-surface': '#201d1a',
          '--ui-surface-muted': '#2a2621',
          '--ui-text': '#f3ede2',
          '--ui-accent': '#e06d58',
          '--ui-accent-contrast': '#171513',
        },
      },
    },
    {
      id: 'kinetic-poster',
      name: 'Kinetic Poster',
      mode: 'creative',
      source: 'builtin',
      layout_archetype: 'asymmetric-poster',
      plain_summary: '更强排版张力的非对称展示页，适合发布页与作品集。',
      color_rationale: '黑白高对比配电光蓝点缀，聚焦唯一主视觉。',
      copy_voice: '短句有力，靠真实数字说话。',
      contrast_ok: true,
      contrast_issues: [],
      tokens: {
        light: {
          '--ui-bg': '#f6f6f4',
          '--ui-surface': '#ffffff',
          '--ui-surface-muted': '#e7e7e2',
          '--ui-text': '#111111',
          '--ui-accent': '#0f4c81',
          '--ui-accent-contrast': '#ffffff',
        },
        dark: {
          '--ui-bg': '#0f0f10',
          '--ui-surface': '#18181b',
          '--ui-surface-muted': '#232329',
          '--ui-text': '#f4f4f5',
          '--ui-accent': '#38bdf8',
          '--ui-accent-contrast': '#09090b',
        },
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
let showImportDrawer = false;
let exportedBundleText = '';
let exportedPackId = '';
let pendingDeleteId = '';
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

function applyState(next) {
  if (!next || typeof next !== 'object') return;
  const target = next.state && typeof next.state === 'object' ? next.state : next;
  if (!target.prefs && !target.taste_profile && !target.packs) return;
  currentState = target;
  renderAll();
}

async function callServer(toolName, args = {}) {
  showBanner('');
  setStatus('保存中…', 'saving');
  if (isStandalone) {
    setStatus('预览模式（未连接服务）', 'idle');
    showBanner('当前处于独立预览页；放入插件运行后会自动写入真实配置。', 'warn');
    return { ok: true, state: currentState };
  }
  try {
    const res = await app.callServerTool({ name: toolName, arguments: args });
    const sc = res?.structuredContent;
    if (res?.isError || sc?.ok === false) {
      const msg = sc?.error || res?.content?.[0]?.text || '操作未成功';
      setStatus('保存失败', 'error');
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

function renderTasteTab() {
  const container = dom.panels.taste;
  container.replaceChildren();
  const profile = currentState.taste_profile || {};
  const wsPath = currentState.project?.workspace_path || '';

  const saveProfilePatch = (patch) => {
    const next = {
      default_mode: patch.default_mode ?? profile.default_mode ?? 'standard',
      whitespace_pref: patch.whitespace_pref ?? profile.whitespace_pref ?? 'balanced',
      copy_voice: patch.copy_voice ?? profile.copy_voice ?? '',
      liked_traits: patch.liked_traits ?? profile.liked_traits ?? [],
      disliked_traits: patch.disliked_traits ?? profile.disliked_traits ?? [],
      workspace_path: wsPath,
    };
    currentState.taste_profile = { ...profile, ...next };
    renderTasteTab();
    return callServer('app_save_taste_profile', next);
  };

  const voiceInput = el('input', {
    type: 'text',
    className: 'text-input',
    value: profile.copy_voice || '',
    placeholder: '例：像工具说明书一样直白交代操作和结果，不用口号',
    'aria-label': '文案语气偏好',
  });

  const makeTraitBlock = (label, items, key) => {
    const addInput = el('input', {
      type: 'text',
      className: 'text-input',
      placeholder: key === 'liked_traits' ? '添加喜欢的风格特征…' : '添加不想看到的套路…',
      'aria-label': label,
    });
    const addTrait = () => {
      const v = addInput.value.trim();
      if (!v) return;
      const list = Array.from(new Set([...(items || []), v]));
      addInput.value = '';
      saveProfilePatch({ [key]: list });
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
      el(
        'div',
        { className: 'row-inline' },
        addInput,
        el('button', { type: 'button', className: 'btn btn-quiet', textContent: '添加', onClick: addTrait }),
      ),
    );
  };

  const profileCard = el(
    'section',
    { className: 'card' },
    el(
      'div',
      { className: 'card-header' },
      el('h2', { className: 'card-title', textContent: '个人默认视觉品味' }),
      el('span', { className: 'tag-pill', textContent: '全局通用' }),
    ),
    el(
      'div',
      { className: 'field-grid two-col' },
      el(
        'div',
        { className: 'field-group' },
        el('span', { className: 'field-label', textContent: '新页面默认基调（工具/账本类仍优先保持克制）' }),
        el(
          'div',
          { className: 'segmented' },
          [
            ['standard', '稳妥克制 (标准)'],
            ['creative', '更有惊喜 (创意)'],
          ].map(([val, label]) =>
            el('button', {
              type: 'button',
              className: `seg-btn ${profile.default_mode === val ? 'active' : ''}`,
              textContent: label,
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
          [
            ['airy', '留白充裕'],
            ['balanced', '均衡适中'],
            ['dense', '信息紧凑'],
          ].map(([val, label]) =>
            el('button', {
              type: 'button',
              className: `seg-btn ${profile.whitespace_pref === val ? 'active' : ''}`,
              textContent: label,
              onClick: () => saveProfilePatch({ whitespace_pref: val }),
            }),
          ),
        ),
      ),
    ),
    el(
      'div',
      { className: 'field-group', style: 'margin-top: 12px;' },
      el('span', { className: 'field-label', textContent: '界面文案语气要求' }),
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
      { className: 'field-grid two-col', style: 'margin-top: 12px;' },
      makeTraitBlock('偏好的视觉习惯', profile.liked_traits, 'liked_traits'),
      makeTraitBlock('讨厌的 AI 套路（忌口）', profile.disliked_traits, 'disliked_traits'),
    ),
  );

  // Import bundle drawer
  const importTextarea = el('textarea', {
    className: 'textarea-input',
    placeholder: '粘贴 {"schema": "ui-pack-bundle-1", ...} 风格包 JSON',
    'aria-label': '风格包 JSON 内容',
  });
  const importDrawer = showImportDrawer
    ? el(
        'div',
        { className: 'drawer-box' },
        el('p', { className: 'field-label', textContent: '导入便携风格包（仅支持无外链纯样式主题）' }),
        importTextarea,
        el(
          'div',
          { className: 'row-inline', style: 'margin-top: 8px;' },
          el('button', {
            type: 'button',
            className: 'btn btn-primary btn-quiet',
            textContent: '确认导入',
            onClick: async () => {
              const res = await callServer('app_import_pack_bundle', {
                bundle_json: importTextarea.value,
                workspace_path: wsPath,
              });
              if (res && res.ok !== false) {
                showImportDrawer = false;
                if (res.contrast_issues?.length) {
                  showBanner(`已导入，但检测到配色对比度偏低：${res.contrast_issues[0]}`, 'warn');
                } else {
                  showBanner(`已导入风格包 ${res.pack_id}。`, 'info');
                }
                renderTasteTab();
              }
            },
          }),
          el('button', {
            type: 'button',
            className: 'btn btn-quiet',
            textContent: '取消',
            onClick: () => {
              showImportDrawer = false;
              renderTasteTab();
            },
          }),
        ),
      )
    : null;

  const exportDrawer = exportedBundleText
    ? el(
        'div',
        { className: 'drawer-box' },
        el(
          'div',
          { className: 'card-header' },
          el('span', { className: 'field-label', textContent: `导出结果：${exportedPackId}` }),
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
                  showBanner('剪贴板不可用，请手动全选文本框复制。', 'warn');
                }
              },
            }),
            el('button', {
              type: 'button',
              className: 'btn btn-quiet',
              textContent: '关闭',
              onClick: () => {
                exportedBundleText = '';
                exportedPackId = '';
                renderTasteTab();
              },
            }),
          ),
        ),
        el('textarea', { className: 'textarea-input', readonly: true, textContent: exportedBundleText }),
      )
    : null;

  const packs = currentState.packs || [];
  const packCards = packs.map((pack) => {
    const t = pack.tokens?.[packPreviewTheme] || pack.tokens?.light || {};
    const bg = safeColor(t['--ui-bg'], '#f6f6f4');
    const surf = safeColor(t['--ui-surface'], '#ffffff');
    const muted = safeColor(t['--ui-surface-muted'], '#e5e5e5');
    const ink = safeColor(t['--ui-text'], '#111111');
    const acc = safeColor(t['--ui-accent'], '#1d4ed8');
    const accInk = safeColor(t['--ui-accent-contrast'], '#ffffff');

    const swatchBox = el(
      'div',
      { className: 'swatch-strip', style: `background:${bg}; color:${ink};` },
      el(
        'div',
        { className: 'swatch-dots' },
        el('span', { className: 'swatch-dot', style: `background:${surf};`, title: 'Surface' }),
        el('span', { className: 'swatch-dot', style: `background:${muted};`, title: 'Muted' }),
        el('span', { className: 'swatch-dot', style: `background:${acc};`, title: 'Accent' }),
      ),
      el('span', { className: 'swatch-sample', textContent: pack.layout_archetype || 'custom-layout' }),
      el('span', { className: 'swatch-cta', style: `background:${acc}; color:${accInk};`, textContent: '主按钮' }),
    );

    const actions = [];
    if (hostCaps?.updateModelContext) {
      actions.push(
        el('button', {
          type: 'button',
          className: 'btn btn-primary btn-quiet',
          textContent: '带入本轮对话参考',
          onClick: async () => {
            try {
              const lightBg = pack.tokens?.light?.['--ui-bg'] || '';
              const lightAcc = pack.tokens?.light?.['--ui-accent'] || '';
              await app.updateModelContext({
                content: [
                  {
                    type: 'text',
                    text: `用户在 MAUS Studio 选中了风格包 "${pack.name}" (${pack.id}, source=${pack.source}, mode=${pack.mode}, archetype=${pack.layout_archetype || 'default'})。摘要：${pack.plain_summary || ''}；色板参考：bg=${lightBg}, accent=${lightAcc}。`,
                  },
                ],
              });
              showBanner(`已把「${pack.name}」设为本轮对话待发送的风格参考。`, 'info');
            } catch (err) {
              showBanner(`无法带入对话：${err?.message || String(err)}`, 'error');
            }
          },
        }),
      );
    }

    actions.push(
      el('button', {
        type: 'button',
        className: 'btn btn-quiet',
        textContent: '导出分享包',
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
      actions.push(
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
            await callServer('app_delete_personal_pack', { pack_id: pack.id, workspace_path: wsPath });
          },
        }),
      );
    }

    return el(
      'article',
      { className: 'pack-card' },
      el(
        'div',
        {},
        el(
          'div',
          { className: 'card-header' },
          el('h3', { className: 'pack-name', textContent: pack.name }),
          el(
            'div',
            { className: 'pack-meta' },
            el('span', { className: 'tag-pill', textContent: pack.source === 'personal' ? '个人收藏' : '内置预设' }),
            el('span', { className: 'tag-pill', textContent: pack.mode === 'creative' ? '有惊喜' : '稳妥' }),
            pack.contrast_ok === false
              ? el('span', { className: 'tag-pill', style: 'color: var(--danger-text);', textContent: '对比度偏低' })
              : null,
          ),
        ),
        el('p', { className: 'muted-note', textContent: pack.plain_summary || pack.color_rationale || '自定义视觉风格包' }),
      ),
      swatchBox,
      el('div', { className: 'pack-actions' }, actions),
    );
  });

  const galleryCard = el(
    'section',
    { className: 'card' },
    el(
      'div',
      { className: 'card-header' },
      el('h2', { className: 'card-title', textContent: `风格包库（${packs.length} 套）` }),
      el(
        'div',
        { className: 'row-inline' },
        el(
          'div',
          { className: 'segmented' },
          [
            ['light', '浅色色板'],
            ['dark', '深色色板'],
          ].map(([mode, label]) =>
            el('button', {
              type: 'button',
              className: `seg-btn ${packPreviewTheme === mode ? 'active' : ''}`,
              style: 'min-height: 30px; padding: 3px 8px; font-size: 12px;',
              textContent: label,
              onClick: () => {
                packPreviewTheme = mode;
                renderTasteTab();
              },
            }),
          ),
        ),
        el('button', {
          type: 'button',
          className: 'btn btn-quiet',
          textContent: '导入风格包',
          onClick: () => {
            showImportDrawer = !showImportDrawer;
            renderTasteTab();
          },
        }),
      ),
    ),
    importDrawer,
    exportDrawer,
    el('div', { className: 'pack-grid', style: 'margin-top: 10px;' }, packCards),
  );

  container.appendChild(el('div', { className: 'section-stack' }, profileCard, galleryCard));
}

function renderPrefsTab() {
  const container = dom.panels.prefs;
  container.replaceChildren();
  const prefs = currentState.prefs || {};
  const wsPath = currentState.project?.workspace_path || '';

  const savePrefs = (patch) => {
    const next = {
      report: patch.report ?? prefs.report ?? 'plain',
      ask: patch.ask ?? prefs.ask ?? 'brief',
      lang: patch.lang !== undefined ? patch.lang : (prefs.lang_auto ? 'auto' : (prefs.lang || 'auto')),
      workspace_path: wsPath,
    };
    currentState.prefs = { ...prefs, ...next, lang_auto: next.lang === 'auto' ? false : false };
    renderPrefsTab();
    return callServer('app_save_prefs', next);
  };

  const customLangInput = el('input', {
    type: 'text',
    className: 'text-input',
    value: prefs.lang || '',
    placeholder: '如 zh、zh-CN、en（留空为自动识别）',
    'aria-label': '自定义语言代码',
  });

  const card = el(
    'section',
    { className: 'card section-stack' },
    el('div', {}, el('h2', { className: 'card-title', textContent: '通用沟通偏好' }), el('p', { className: 'muted-note', textContent: '跨项目保存你在对话里的表达深度、提问节奏与语言习惯。' })),
    el(
      'div',
      { className: 'field-group' },
      el('span', { className: 'field-label', textContent: '汇报说话方式' }),
      el(
        'div',
        { className: 'segmented' },
        [
          ['plain', '大白话（推荐）'],
          ['balanced', '均衡说明'],
          ['technical', '技术细节'],
        ].map(([val, label]) =>
          el('button', {
            type: 'button',
            className: `seg-btn ${prefs.report === val ? 'active' : ''}`,
            textContent: label,
            onClick: () => savePrefs({ report: val }),
          }),
        ),
      ),
    ),
    el(
      'div',
      { className: 'field-group' },
      el('span', { className: 'field-label', textContent: '开工前提问风格' }),
      el(
        'div',
        { className: 'segmented' },
        [
          ['brief', '精简开局（先做再微调）'],
          ['thorough', '一次问透（先对齐细节）'],
        ].map(([val, label]) =>
          el('button', {
            type: 'button',
            className: `seg-btn ${prefs.ask === val ? 'active' : ''}`,
            textContent: label,
            onClick: () => savePrefs({ ask: val }),
          }),
        ),
      ),
    ),
    el(
      'div',
      { className: 'field-group' },
      el('span', { className: 'field-label', textContent: '回复语言' }),
      el(
        'div',
        { className: 'segmented' },
        [
          ['auto', prefs.lang_auto ? `自动识别 (当前 ${prefs.lang || 'auto'})` : '自动识别'],
          ['zh', '简体中文 (zh)'],
          ['en', 'English (en)'],
        ].map(([val, label]) => {
          const isActive = val === 'auto' ? (!prefs.lang || prefs.lang_auto) : (!prefs.lang_auto && prefs.lang === val);
          return el('button', {
            type: 'button',
            className: `seg-btn ${isActive ? 'active' : ''}`,
            textContent: label,
            onClick: () => savePrefs({ lang: val }),
          });
        }),
      ),
      el(
        'div',
        { className: 'row-inline', style: 'margin-top: 6px;' },
        customLangInput,
        el('button', {
          type: 'button',
          className: 'btn btn-quiet',
          textContent: '应用语言代码',
          onClick: () => savePrefs({ lang: customLangInput.value.trim() || 'auto' }),
        }),
      ),
    ),
    el('p', {
      className: 'muted-note',
      textContent: '说明：像“我去睡了，按你推荐的推进”这类单次会话指令只在本轮对话临时生效，面板不会把它存成永久规则。',
    }),
  );

  container.appendChild(card);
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

  const loaderCard = el(
    'section',
    { className: 'card' },
    el(
      'div',
      { className: 'card-header' },
      el('h2', { className: 'card-title', textContent: '当前项目检查配置' }),
      el('span', { className: 'tag-pill', textContent: proj.package_label || '未加载' }),
    ),
    el(
      'div',
      { className: 'row-inline' },
      wsInput,
      el('button', { type: 'button', className: 'btn btn-primary btn-quiet', textContent: '读取项目', onClick: loadWorkspace }),
    ),
    proj.error ? el('p', { className: 'muted-note', style: 'margin-top:8px; color: var(--danger-text);', textContent: proj.error }) : null,
  );

  const stack = [loaderCard];

  if (proj.loaded) {
    const mods = proj.modules || [];
    const hasPrefix = (prefix) => mods.some((m) => m === prefix || m.startsWith(`${prefix}:`));
    const hasExact = (m) => mods.includes(m);
    const disabled = !proj.editable;

    if (proj.sealed) {
      stack.push(
        el('div', {
          className: 'alert-banner is-warn',
          textContent: `已锁定为只读视图（原因：${proj.seal_reason || '严格防篡改保护'}）。如需增减模块，请让助手在对话中按规程解锁并重新封签。`,
        }),
      );
    } else if (!proj.profile_exists) {
      stack.push(
        el('div', {
          className: 'alert-banner is-warn',
          textContent: '该项目尚未写入配置（轻量模式或刚新建）。可在下方发起对话让助手协助定档与开启检查。',
        }),
      );
    }

    const toggleModule = (module, enabled) =>
      callServer('app_toggle_project_module', {
        workspace_path: proj.workspace_path,
        module,
        enabled,
      });

    const secLevel = hasExact('security:full') ? 'security:full' : hasExact('security:light') ? 'security:light' : 'none';

    const modulesCard = el(
      'section',
      { className: 'card' },
      el('h3', { className: 'card-title', textContent: '安全功能开关（仅标准档未锁定项目可改）' }),
      el(
        'div',
        { className: 'toggle-row' },
        el('div', {}, el('strong', { textContent: '前端设计工作流与视觉门禁' }), el('p', { className: 'muted-note', textContent: '含画板定调、配色对比度、溢出/字体数量静态拦截与自拍验收。' })),
        el(
          'div',
          { className: 'segmented' },
          [
            [true, '开启'],
            [false, '关闭'],
          ].map(([flag, label]) =>
            el('button', {
              type: 'button',
              disabled,
              className: `seg-btn ${hasPrefix('ui') === flag ? 'active' : ''}`,
              textContent: label,
              onClick: () => toggleModule('ui', flag),
            }),
          ),
        ),
      ),
      el(
        'div',
        { className: 'toggle-row' },
        el('div', {}, el('strong', { textContent: 'AI 提示词与说明文档检查' }), el('p', { className: 'muted-note', textContent: '看管技能书与提示词行数、禁止词与跨端写法。' })),
        el(
          'div',
          { className: 'segmented' },
          [
            [true, '开启'],
            [false, '关闭'],
          ].map(([flag, label]) =>
            el('button', {
              type: 'button',
              disabled,
              className: `seg-btn ${hasPrefix('prompt') === flag ? 'active' : ''}`,
              textContent: label,
              onClick: () => toggleModule('prompt', flag),
            }),
          ),
        ),
      ),
      el(
        'div',
        { className: 'toggle-row' },
        el('div', {}, el('strong', { textContent: '安全风险扫描' }), el('p', { className: 'muted-note', textContent: '密钥与权限检查等级。' })),
        el(
          'div',
          { className: 'segmented' },
          [
            ['none', '关闭'],
            ['security:light', '基础版'],
            ['security:full', '完整防线'],
          ].map(([lvl, label]) =>
            el('button', {
              type: 'button',
              disabled,
              className: `seg-btn ${secLevel === lvl ? 'active' : ''}`,
              textContent: label,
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
      modulesCard.appendChild(
        el(
          'div',
          { className: 'row-inline', style: 'margin-top: 12px;' },
          el('button', {
            type: 'button',
            className: 'btn btn-primary',
            textContent: proj.profile_exists ? '让助手帮我调整或重签项目配置' : '让助手帮我初始化项目配置',
            onClick: async () => {
              const actionText = proj.profile_exists
                ? `请帮我检查并调整项目 ${proj.workspace_path} 的 MAUS 配置（如开启或更新前端工作流及防篡改锁定）。`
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

    stack.push(modulesCard);

    const fp = proj.frontend_pack || {};
    const packCard = el(
      'section',
      { className: 'card' },
      el('div', { className: 'card-header' }, el('h3', { className: 'card-title', textContent: '项目前端视觉契约' }), el('span', { className: 'tag-pill', textContent: fp.present ? '已定调' : '暂未生成' })),
      fp.present
        ? el(
            'div',
            { className: 'kv-list' },
            Object.entries(fp.sections || {}).map(([k, v]) =>
              el('div', { className: 'kv-item' }, el('span', { className: 'kv-key', textContent: k }), el('span', { textContent: v })),
            ),
          )
        : el('p', { className: 'muted-note', textContent: '尚未发现 docs/spec/03-frontend-pack.md；开启前端工作流并完成画板定调后会在这里展示只读摘要。' }),
    );
    stack.push(packCard);
  }

  container.appendChild(el('div', { className: 'section-stack' }, stack));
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
  renderTasteTab();
  renderPrefsTab();
  renderProjectTab();
}

dom.tabButtons.forEach((btn) => {
  btn.addEventListener('click', () => switchTab(btn.dataset.tab));
});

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

  app.ontoolinput = () => {
    setStatus('正在加载…', 'saving');
  };
  app.ontoolresult = (result) => {
    receivedToolResult = true;
    setStatus('已同步', 'idle');
    if (result?.structuredContent) applyState(result.structuredContent);
  };
  app.ontoolcancelled = () => {
    setStatus('已取消', 'idle');
  };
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
      if (!receivedToolResult) {
        await callServer('app_get_state', {});
      }
    }, 250);
  } catch (err) {
    setStatus('握手失败', 'error');
    showBanner(`MCP App 初始化失败：${err?.message || String(err)}`, 'error');
    renderAll();
  }
}

boot();
