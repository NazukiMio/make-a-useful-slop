import { localizeDesignTool, localizePack } from '../copy-zh.js';
import { deliverAction, el, safeSwatch } from '../dom.js';
import { packKeyOf, packSwatches, renderSpecimenThumb } from '../specimen-thumb.js';
import { canonicalLearningMode } from '../../../core/validators.js';

const TIER_LABELS = {
  light: '轻量保护',
  standard: '标准保护',
  strict: '严格保护',
};

const LEARNING_SHORT = {
  ask: '主动询问',
  silent_promote: '静默自动升规',
  silent_wait: '静默暂存待审',
  off: '仅手动录入',
};

const TRIGGER_LABELS = {
  ui: '界面',
  report: '汇报',
  code: '代码',
  plan: '规划',
  security: '安全',
  other: '通用',
};

const MODULE_TICKS = [
  { key: 'ui', label: '视觉' },
  { key: 'prompt', label: '文案' },
  { key: 'delivery', label: '验证' },
  { key: 'critique', label: '范围' },
  { key: 'review', label: '评审' },
  { key: 'structure', label: '边界' },
  { key: 'security', label: '安全' },
];

function svgEl(tag, attrs = {}) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== undefined && v !== null) node.setAttribute(k, String(v));
  }
  return node;
}

function buildGuardrailRingSvg(activeCount, totalCount = 7) {
  const radius = 38;
  const circ = 2 * Math.PI * radius;
  const ratio = Math.max(0, Math.min(1, Number(activeCount || 0) / Math.max(1, totalCount)));
  const targetOffset = circ * (1 - ratio);

  const svg = svgEl('svg', {
    class: 'ops-ring-svg',
    viewBox: '0 0 96 96',
    'aria-hidden': 'true',
  });
  svg.style.setProperty('--ring-circ', circ.toFixed(2));
  svg.style.setProperty('--ring-target', targetOffset.toFixed(2));

  const track = svgEl('circle', {
    class: 'ops-ring-track',
    cx: '48',
    cy: '48',
    r: String(radius),
  });
  const fill = svgEl('circle', {
    class: `ops-ring-fill ${activeCount === 0 ? 'is-empty' : ''}`,
    cx: '48',
    cy: '48',
    r: String(radius),
    'stroke-dasharray': circ.toFixed(2),
    'stroke-dashoffset': targetOffset.toFixed(2),
  });
  svg.appendChild(track);
  svg.appendChild(fill);
  return svg;
}

function pickActivePack(packs, project, taste) {
  if (!packs.length) return null;
  const fpText = `${project.frontend_pack?.path || ''} ${Object.values(project.frontend_pack?.sections || {}).join(' ')}`.toLowerCase();
  const fromFp = packs.find((p) => p.id && fpText.includes(String(p.id).toLowerCase()));
  if (fromFp) return fromFp;
  const preferredId = taste.active_pack_id || taste.default_pack_id;
  if (preferredId) {
    const fromTaste = packs.find((p) => p.id === preferredId);
    if (fromTaste) return fromTaste;
  }
  return packs.find((p) => p.source === 'personal')
    || packs.find((p) => p.mode === (taste.default_mode || 'creative'))
    || packs[0];
}

function extractFiveSwatches(pack, previewTheme) {
  const rawTok = (previewTheme === 'dark' && pack?.tokens?.dark && Object.keys(pack.tokens.dark).length)
    ? pack.tokens.dark
    : (pack?.tokens?.light || {});
  const coreThree = packSwatches(pack, previewTheme);
  const candidates = [
    rawTok['--ui-bg'] || rawTok['--bg-canvas-start'] || coreThree[0],
    rawTok['--ui-surface'] || rawTok['--ui-surface-muted'] || coreThree[0],
    rawTok['--ui-text'] || rawTok['--text-primary'] || coreThree[1],
    rawTok['--ui-accent'] || rawTok['--accent-coral'] || coreThree[2],
    rawTok['--ui-border-strong'] || rawTok['--ui-text-muted'] || coreThree[1],
  ];
  return candidates.map((hex, i) => safeSwatch(hex, coreThree[i % coreThree.length]));
}

export function renderWelcomeView(state, actions) {
  const {
    project = {},
    packs = [],
    prefs = {},
    taste_profile: taste = {},
    habits: habitsDoc = { habits: [] },
    project_habits: projHabitsDoc = { habits: [] },
    spokesperson = {},
    custom_tools: customDoc,
    design_tools: designTools = [],
    host_plugins: hostPlugins = [],
    saved_projects: savedProjects = [],
    live_session: liveSession = {},
    config_dir: cfgDir = '~/.config/make-a-useful-slop',
    shortcut_prefix: cmdPrefix = 'maus',
  } = state.data;

  const isEntering = state.opsEntering !== false;
  const activeMods = new Set(project.modules || []);
  const hasMod = (prefix) => [...activeMods].some((m) => m === prefix || m.startsWith(`${prefix}:`));
  const visualOn = ['ui', 'prompt'].filter(hasMod).length;
  const codeSecOn = ['delivery', 'critique', 'review', 'structure', 'security'].filter(hasMod).length;
  const totalOn = visualOn + codeSecOn;

  const shortProjName = project.workspace_path
    ? (project.workspace_path.split('/').filter(Boolean).slice(-1)[0] || project.workspace_path)
    : '未绑定项目目录';
  const tierLabel = TIER_LABELS[project.tier] || project.package_label || '标准保护';
  const hasFrontendPack = Boolean(project.frontend_pack?.present);

  const globalHabits = habitsDoc?.habits || [];
  const projectHabits = projHabitsDoc?.habits || [];
  const enabledGlobal = globalHabits.filter((h) => h.enabled !== false);
  const enabledProject = projectHabits.filter((h) => h.enabled !== false);
  const allEnabledHabits = [...enabledGlobal, ...enabledProject];
  const pendingCandidates = spokesperson?.candidates || [];
  const learningMode = canonicalLearningMode(spokesperson?.learning_mode || prefs?.preference_learning || 'ask');

  const connectedDesign = designTools.filter((t) => t.connected || t.installed);
  const customList = Array.isArray(customDoc) ? customDoc : (customDoc?.tools || []);
  const unmatchedPlugins = hostPlugins.filter((p) => !p.connected && !p.imported);
  const totalConnectedTools = connectedDesign.length + customList.length;

  const liveWs = liveSession?.workspace_path || '';
  const showLiveBind = Boolean(liveWs && liveWs !== project.workspace_path);

  // Urgent single primary CTA (<5% visual emphasis)
  let heroHeadline = `${shortProjName} · 准备就绪`;
  let primaryLabel = '进入前端风格库 →';
  let primaryAction = () => actions.navigate('styles');

  if (!project.loaded) {
    heroHeadline = '先关联当前工作的项目目录';
    primaryLabel = '去登记当前项目 →';
    primaryAction = () => actions.navigate('project');
  } else if (!project.profile_exists) {
    heroHeadline = `${shortProjName} 尚未启用保护门禁`;
    primaryLabel = '开启项目保护 →';
    primaryAction = () => actions.navigate('project');
  } else if (project.legacy_layout) {
    heroHeadline = `${shortProjName} 仍在使用旧版 .guardrails/ 结构`;
    primaryLabel = '一键升级到新版 MAUS →';
    primaryAction = () => deliverAction(
      `/${cmdPrefix}-upgrade 请帮我把项目「${project.workspace_path}」从旧版 MAUS 升级到新版外置裁判与 .maus/ 配置（先只读预览变动，等我确认后再执行）。`,
      '一键升级旧版 MAUS',
      actions,
      { mode: 'current' },
    );
  } else if (pendingCandidates.length > 0) {
    heroHeadline = `${shortProjName} 有 ${pendingCandidates.length} 条新习惯待确认`;
    primaryLabel = '处理待定习惯 →';
    primaryAction = () => actions.navigate('interaction');
  } else if (!hasFrontendPack) {
    heroHeadline = `${shortProjName} 待选定前端视觉契约`;
    primaryLabel = '挑选并对比风格 →';
    primaryAction = () => actions.navigate('styles');
  }

  const heroBadgeText = !project.loaded
    ? '未打开目录'
    : (project.sealed ? '严格锁定' : (project.profile_exists ? `${tierLabel} · ${totalOn}/7` : '待开启门禁'));

  const heroSection = el(
    'section',
    { className: `ops-hero ${isEntering ? 'ops-reveal' : ''}` },
    el(
      'div',
      { className: 'ops-hero-meta' },
      el(
        'div',
        { className: 'ops-hero-eyebrow' },
        el(
          'span',
          { className: `badge metric-num ${project.sealed ? 'chip-warn' : (project.profile_exists ? 'chip-ok' : '')}` },
          heroBadgeText,
        ),
        el('span', { className: 'mono-sm ops-ws-path' }, project.workspace_path || '尚未选择工作区'),
        showLiveBind
          ? el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline btn-compact',
                onClick: () => actions.bindLiveSession(liveWs),
              },
              '切回当前会话',
            )
          : null,
      ),
      el('h1', { className: 'ops-hero-title' }, heroHeadline),
      el(
        'p',
        { className: 'ops-hero-sub metric-num' },
        `${savedProjects.length} 个已登记项目 · ${packs.length} 套画板 · ${allEnabledHabits.length} 条生效习惯 · ${totalConnectedTools} 个工具就绪`,
      ),
    ),
    el(
      'div',
      { className: 'ops-hero-actions' },
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-primary',
          onClick: primaryAction,
        },
        primaryLabel,
      ),
      el(
        'button',
        {
          type: 'button',
          id: 'open-portable-archive',
          'data-focus-key': 'open-portable-archive',
          'aria-haspopup': 'dialog',
          className: 'btn btn-outline ops-interactive',
          onClick: () => actions.setProfileModalOpen(true),
        },
        '便携档案 ↗',
      ),
    ),
  );

  // Left Primary Anchor: Guardrail Ring + Sub-bars + 7 Module Ticks
  const visualRatio = Math.max(0, Math.min(1, visualOn / 2));
  const codeRatio = Math.max(0, Math.min(1, codeSecOn / 5));

  const leftAnchor = el(
    'section',
    { className: `ops-anchor ops-anchor-guard ops-interactive ${isEntering ? 'ops-reveal ops-delay-1' : ''}` },
    el(
      'div',
      { className: 'ops-anchor-head' },
      el('span', { className: 'ops-kicker' }, '项目门禁健康度'),
      el('button', { type: 'button', className: 'ledger-link', onClick: () => actions.navigate('project') }, '调整门禁 →'),
    ),
    el(
      'div',
      { className: 'ops-shield-body' },
      el(
        'div',
        { className: 'ops-ring-wrap' },
        buildGuardrailRingSvg(totalOn, 7),
        el(
          'div',
          { className: 'ops-ring-center' },
          el('strong', { className: 'ops-ring-num metric-num' }, `${totalOn}/7`),
          el('span', { className: 'ops-ring-cap' }, '已启用'),
        ),
      ),
      el(
        'div',
        { className: 'ops-shield-stats' },
        el(
          'div',
          { className: 'ops-datum-block' },
          el('strong', { className: 'ops-datum metric-num' }, tierLabel),
          el(
            'p',
            { className: 'ops-tel-sub' },
            `${project.design_brief?.present ? '立项书已记录' : '尚未建立立项书'} · ${hasFrontendPack ? '视觉契约已绑定' : '未选前端风格'}`,
          ),
        ),
        el(
          'div',
          { className: 'ops-meter-list' },
          el(
            'div',
            { className: 'ops-meter-row' },
            el('span', { className: 'ops-meter-name' }, '视觉与文案'),
            el(
              'div',
              { className: 'ops-meter-track' },
              el('span', {
                className: 'ops-bar-fill is-peak',
                style: { '--bar-target': String(visualRatio) },
              }),
            ),
            el('span', { className: 'ops-meter-val metric-num' }, `${visualOn}/2`),
          ),
          el(
            'div',
            { className: 'ops-meter-row' },
            el('span', { className: 'ops-meter-name' }, '工程与安全'),
            el(
              'div',
              { className: 'ops-meter-track' },
              el('span', {
                className: 'ops-bar-fill',
                style: { '--bar-target': String(codeRatio) },
              }),
            ),
            el('span', { className: 'ops-meter-val metric-num' }, `${codeSecOn}/5`),
          ),
        ),
      ),
    ),
    el(
      'div',
      { className: 'ops-mod-ticks', role: 'list', 'aria-label': '七项门禁开关状态' },
      ...MODULE_TICKS.map((m) => {
        const active = hasMod(m.key);
        return el(
          'button',
          {
            type: 'button',
            role: 'listitem',
            className: `ops-mod-tick ${active ? 'is-on' : ''}`,
            onClick: () => actions.navigate('project'),
          },
          el('span', { className: 'ops-mod-dot', 'aria-hidden': 'true' }),
          el('span', {}, m.label),
        );
      }),
    ),
  );

  // Right Primary Anchor: Single Active Style Showcase + Swatches
  const activePack = pickActivePack(packs, project, taste);
  const activeZh = activePack ? localizePack(activePack) : null;
  const activeKey = activePack ? packKeyOf(activePack) : '';
  const swatches = activePack ? extractFiveSwatches(activePack, state.previewTheme) : [];

  const rightAnchor = el(
    'section',
    { className: `ops-anchor ops-anchor-style ops-interactive ${isEntering ? 'ops-reveal ops-delay-2' : ''}` },
    el(
      'div',
      { className: 'ops-anchor-head' },
      el('span', { className: 'ops-kicker' }, '前端视觉契约'),
      el('span', { className: `badge ${hasFrontendPack ? 'chip-ok' : ''}` }, hasFrontendPack ? '已绑定' : '预览参考'),
    ),
    activePack
      ? el(
          'div',
          { className: 'ops-style-showcase' },
          el(
            'button',
            {
              type: 'button',
              className: 'specimen-click-surface ops-style-preview',
              'aria-label': `查看「${activeZh.subtitle}」风格规格`,
              onClick: () => actions.navigate('styleDetail', activeKey),
            },
            renderSpecimenThumb(activePack, activeZh, { theme: state.previewTheme, schematic: true }),
          ),
          el(
            'div',
            { className: 'ops-style-meta' },
            el(
              'div',
              { className: 'ops-style-title-row' },
              el('strong', { className: 'ops-style-name' }, activeZh.subtitle),
              el('span', { className: 'badge' }, activePack.mode === 'creative' ? '张力创意型' : '稳健秩序型'),
            ),
            el('p', { className: 'ops-style-summary' }, activeZh.summary),
            el(
              'div',
              { className: 'ops-swatch-ribbon', 'aria-label': '当前调色板五色标本' },
              ...swatches.map((hex) => el('span', { className: 'ops-swatch-chip', style: { backgroundColor: hex }, title: hex })),
            ),
          ),
        )
      : el(
          'div',
          { className: 'empty-ledger-box' },
          el('p', { className: 'help-note' }, '还没有可用风格卡，先挑选或拆解参考网站。'),
        ),
    el(
      'div',
      { className: 'ops-anchor-foot' },
      el('button', { type: 'button', className: 'ledger-link', onClick: () => actions.navigate('styles') }, '进入风格库 →'),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline btn-compact',
          onClick: () =>
            deliverAction(
              `/${cmdPrefix}-new-style 我准备发送参考网址或截图，请帮我拆解成个人风格卡。`,
              '拆解参考网站指令',
              actions,
              { mode: 'quick', title: 'MAUS · 收录新风格卡', tags: ['maus-style'] },
            ),
        },
        '+ 拆解网站',
      ),
    ),
  );

  const stageGrid = el('div', { className: 'ops-stage-grid' }, leftAnchor, rightAnchor);

  // Row 3: 3-Column Hairline Telemetry Band
  // Col 1: Learning & Habits (single-peak distribution + inline pending candidate)
  const triggerCounts = {};
  for (const h of allEnabledHabits) {
    const key = TRIGGER_LABELS[h.trigger] ? h.trigger : 'other';
    triggerCounts[key] = (triggerCounts[key] || 0) + 1;
  }
  const distEntries = Object.entries(triggerCounts).sort((a, b) => b[1] - a[1]);
  const peakKey = distEntries.length ? distEntries[0][0] : '';
  const topCandidate = pendingCandidates[0] || null;

  const colHabits = el(
    'section',
    { className: `ops-telemetry-col ${isEntering ? 'ops-reveal ops-delay-2' : ''}` },
    el(
      'div',
      { className: 'ops-anchor-head' },
      el('span', { className: 'ops-kicker' }, '让 MAUS 更了解你'),
      el('span', { className: 'badge' }, LEARNING_SHORT[learningMode] || '主动询问'),
    ),
    el(
      'div',
      { className: 'ops-tel-num-row' },
      el('strong', { className: 'ops-datum-sm metric-num' }, String(allEnabledHabits.length)),
      el('span', { className: 'ops-unit' }, '条习惯已生效'),
    ),
    el(
      'p',
      { className: 'ops-tel-sub metric-num' },
      `待确认 ${pendingCandidates.length} 条 · 全局 ${enabledGlobal.length} / 项目 ${enabledProject.length}`,
    ),
    distEntries.length
      ? el(
          'div',
          { className: 'ops-dist-wrap' },
          el(
            'div',
            { className: 'ops-dist-bar', 'aria-label': '习惯触发场景分布' },
            ...distEntries.map(([key, count]) =>
              el('span', {
                className: `ops-dist-seg ops-bar-fill ${key === peakKey ? 'is-peak' : ''}`,
                style: { flexGrow: String(count), '--bar-target': '1' },
                title: `${TRIGGER_LABELS[key] || key}: ${count}`,
              }),
            ),
          ),
          el(
            'div',
            { className: 'ops-dist-legend metric-num' },
            distEntries.slice(0, 3).map(([key, count]) => `${TRIGGER_LABELS[key] || key} ${count}`).join(' · '),
          ),
        )
      : el('p', { className: 'ops-tel-sub' }, '尚未建立习惯分布，随手记一条即可自动积累。'),
    topCandidate
      ? el(
          'div',
          { className: 'ops-cand-inline' },
          el(
            'div',
            { className: 'ops-cand-copy' },
            el('span', { className: 'ops-cand-label metric-num' }, `待审 ${topCandidate.count || topCandidate.hits || 1}/${topCandidate.threshold || 3}`),
            el('span', { className: 'ops-cand-rule' }, topCandidate.rule || topCandidate.id),
          ),
          el(
            'div',
            { className: 'ops-cand-btns' },
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-primary btn-compact',
                onClick: () => actions.resolveHabitCandidate('accept', topCandidate.id, { scope: 'global' }),
              },
              '采纳',
            ),
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline btn-compact',
                onClick: () => actions.resolveHabitCandidate('dismiss', topCandidate.id),
              },
              '忽略',
            ),
          ),
        )
      : null,
    el('button', { type: 'button', className: 'ledger-link', onClick: () => actions.navigate('interaction') }, '管理习惯与规则 →'),
  );

  // Col 2: Tool Integration Status
  const colTools = el(
    'section',
    { className: `ops-telemetry-col ${isEntering ? 'ops-reveal ops-delay-3' : ''}` },
    el(
      'div',
      { className: 'ops-anchor-head' },
      el('span', { className: 'ops-kicker' }, '工具协同'),
      unmatchedPlugins.length ? el('span', { className: 'badge chip-warn metric-num' }, `${unmatchedPlugins.length} 待收编`) : null,
    ),
    el(
      'div',
      { className: 'ops-tel-num-row' },
      el('strong', { className: 'ops-datum-sm metric-num' }, String(totalConnectedTools)),
      el('span', { className: 'ops-unit' }, '个扩展已就绪'),
    ),
    (connectedDesign.length || customList.length)
      ? el(
          'div',
          { className: 'ops-tool-list' },
          ...connectedDesign.slice(0, 3).map((t) => {
            const zhT = localizeDesignTool(t);
            return el(
              'div',
              { className: 'ops-tool-row' },
              el('span', { className: 'ops-tool-name' }, el('span', { className: 'live-dot' }), el('span', {}, zhT.name)),
              el('span', { className: `badge ${t.is_pro ? 'chip-ok' : ''}` }, t.is_pro ? 'Pro' : '就绪'),
            );
          }),
          ...customList.slice(0, Math.max(0, 4 - connectedDesign.slice(0, 3).length)).map((c) =>
            el(
              'div',
              { className: 'ops-tool-row' },
              el('span', { className: 'ops-tool-name' }, el('span', { className: 'live-dot' }), el('span', {}, c.name)),
              el('span', { className: 'badge' }, '自用'),
            ),
          ),
        )
      : el('p', { className: 'ops-tel-sub' }, '暂未接入设计画板或外接工具，按需启用即可。'),
    el('button', { type: 'button', className: 'ledger-link', onClick: () => actions.navigate('tools') }, '管理接入与插件 →'),
  );

  // Col 3: Portable Global Archive
  const personalPackCount = packs.filter((p) => p.source === 'personal').length;
  const totalAssets = allEnabledHabits.length + personalPackCount + totalConnectedTools;

  const colPortable = el(
    'section',
    { className: `ops-telemetry-col ${isEntering ? 'ops-reveal ops-delay-3' : ''}` },
    el(
      'div',
      { className: 'ops-anchor-head' },
      el('span', { className: 'ops-kicker' }, '全局便携档案'),
      el('span', { className: 'badge' }, '跨客户端携带'),
    ),
    el(
      'div',
      { className: 'ops-tel-num-row' },
      el('strong', { className: 'ops-datum-sm metric-num' }, String(totalAssets)),
      el('span', { className: 'ops-unit' }, '项个人配置资产'),
    ),
    el(
      'p',
      { className: 'ops-tel-sub metric-num' },
      `${allEnabledHabits.length} 条习惯 · ${personalPackCount} 套个人画板 · ${totalConnectedTools} 个工具`,
    ),
    el('div', { className: 'ops-path-chip mono-sm', title: cfgDir }, cfgDir),
    el(
      'button',
      {
        type: 'button',
        id: 'open-portable-archive-col',
        'data-focus-key': 'open-portable-archive-col',
        'aria-haspopup': 'dialog',
        className: 'btn btn-outline btn-compact ops-interactive',
        onClick: () => actions.setProfileModalOpen(true),
      },
      '打开导出与迁移 ↗',
    ),
  );

  const telemetryGrid = el('div', { className: 'ops-telemetry-grid' }, colHabits, colTools, colPortable);

  return el('div', { className: 'ops-center', 'aria-label': 'MAUS Studio 工作台总览' }, heroSection, stageGrid, telemetryGrid);
}
