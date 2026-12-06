import { slugifyInput } from '../../../core/validators.js';
import { localizeDesignTool, localizePack } from '../copy-zh.js';
import { el, safeSwatch } from '../dom.js';

const SKINS = [
  { id: 'kinetic', label: '纸墨海报' },
  { id: 'editorial', label: '刊物校样' },
  { id: 'workbench', label: '冷灰工作台' },
];

export function renderWelcomeView(state, actions) {
  const {
    project,
    packs = [],
    prefs,
    taste_profile: taste = {},
    habits,
    project_habits: projectHabitsDoc,
    spokesperson: spkMeta,
    custom_tools: customTools,
    design_tools: designTools = [],
    host_plugins: hostPlugins = [],
    saved_projects: savedProjects = [],
    design_libraries: designLibrariesDoc,
  } = state.data;
  const designLibraries = designLibrariesDoc?.libraries || [];

  const enabledGlobalHabits = (habits?.habits || []).filter((h) => h.enabled);
  const enabledProjectHabits = (projectHabitsDoc?.habits || []).filter((h) => h.enabled);
  const learningMode = spkMeta?.preference_learning || prefs?.preference_learning || 'unset';
  const memProv = spkMeta?.memory_provider || habits?.memory_provider || { mode: 'builtin', tool_name: '' };
  const connectedBuiltins = designTools.filter((t) => (t.detected_via || []).length > 0);
  const allCustom = customTools?.tools || [];
  const unmatchedPlugins = hostPlugins.filter(
    (p) => !(p.matched_tool_ids || []).length && !allCustom.some((c) => c.id === p.id || c.id === slugifyInput(p.id, 'host-plugin')),
  );

  // Hero Wide Tile: Current Project Workbench & Stats
  let projStatusBadge = '尚未选择目录';
  let projBadgeCls = 'badge';
  let projSummary = '首次从对话中打开会自动关联并记住当前项目，也可以去「当前项目」手动登记。';
  let projCtaLabel = '登记或管理项目';

  const activeMods = new Set(project.modules || []);
  const hasModPrefix = (prefix) => [...activeMods].some((m) => m === prefix || m.startsWith(`${prefix}:`));
  const visualOnCount = ['ui', 'prompt'].filter((m) => hasModPrefix(m)).length;
  const codeSecOnCount = ['delivery', 'critique', 'review', 'structure', 'security'].filter((m) => hasModPrefix(m)).length;
  const displayModCount = visualOnCount + codeSecOnCount;

  if (project.loaded && project.sealed) {
    projStatusBadge = '已严格锁定（只读）';
    projBadgeCls = 'badge badge-warn';
    projSummary = '已开启防篡改锁定，面板仅查看状态，如需调整需走授权解封。';
    projCtaLabel = '查看当前项目';
  } else if (project.loaded && project.profile_exists) {
    projStatusBadge = `${project.package_label || '标准'}档保护（${displayModCount} 项开启）`;
    projBadgeCls = 'badge badge-ink';
    projSummary = project.design_brief?.present
      ? '项目保护与设计立项已就绪，切换对话后也会自动保留此项目。'
      : '保护已开启，可在「当前项目」按需开关视觉或安全检查。';
    projCtaLabel = '管理当前项目';
  } else if (project.loaded) {
    projStatusBadge = '未开启保护';
    projBadgeCls = 'badge badge-warn';
    projSummary = '目录已识别并记住，进入「当前项目」可一键让助手开启保护。';
    projCtaLabel = '开启项目保护';
  }

  const repoDisplay = project.workspace_path
    ? project.workspace_path.split('/').filter(Boolean).slice(-2).join('/') || project.workspace_path
    : '尚未关联工作区';

  const tileProject = el(
    'article',
    { className: 'bento-hero' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '01 · 当前项目工作台'),
      el('span', { className: projBadgeCls }, projStatusBadge),
    ),
    el('h2', { className: 'tile-title-lg' }, repoDisplay),
    el('p', { className: 'tile-copy' }, projSummary),
    project.loaded
      ? el(
          'div',
          { className: 'bento-stat-strip' },
          el('span', { className: 'bento-stat-pill' }, `视觉和语言 ${visualOnCount}/2`),
          el('span', { className: 'bento-stat-pill' }, `代码和安全 ${codeSecOnCount}/5`),
          el('span', { className: 'bento-stat-pill' }, `已记住项目 ${savedProjects.length} 个`),
        )
      : null,
    savedProjects.length > 1
      ? el(
          'div',
          { className: 'chip-row' },
          ...savedProjects.slice(0, 4).map((sp) => {
            const isCur = sp.workspace_path === project.workspace_path;
            return el(
              'button',
              {
                type: 'button',
                className: `mini-pack-chip ${isCur ? 'badge-ink' : ''}`,
                onClick: () => actions.selectProject(sp.workspace_path),
              },
              sp.name || sp.workspace_path,
            );
          }),
        )
      : null,
    el(
      'div',
      { className: 'tile-foot' },
      el(
        'button',
        { type: 'button', className: 'btn btn-accent', onClick: () => actions.navigate('project') },
        projCtaLabel,
      ),
    ),
  );

  // Metric Tile 2: Frontend Styles Library Stats & Preview Swatches
  const builtinCount = packs.filter((p) => p.source !== 'personal').length;
  const personalCount = packs.filter((p) => p.source === 'personal').length;
  const samplePacks = packs.slice(0, 4);
  const modeLabel = taste.default_mode === 'creative' ? '视觉张力优先' : '稳健克制风';
  const tileStyles = el(
    'article',
    { className: 'bento-tile' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '02 · 前端风格'),
      el('span', { className: 'badge' }, modeLabel),
    ),
    el('div', { className: 'bento-metric-num' }, `${packs.length} 套`),
    el(
      'p',
      { className: 'tile-copy' },
      `内置 ${builtinCount} · 自存 ${personalCount} · 外部设计库 ${designLibraries.length}`,
    ),
    el(
      'div',
      { className: 'mini-deck-strip' },
      ...samplePacks.map((p) =>
        el(
          'button',
          {
            type: 'button',
            className: 'mini-pack-chip',
            onClick: () => actions.navigate('styleDetail', `${p.source || 'builtin'}:${p.id}`),
          },
          el('span', {
            className: 'swatch-dot',
            style: { backgroundColor: safeSwatch(p.tokens?.light?.['--ui-accent']) },
          }),
          el('span', {}, localizePack(p).subtitle),
        ),
      ),
    ),
    el(
      'div',
      { className: 'tile-foot' },
      el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.navigate('styles') }, '打开前端风格'),
      el('button', { type: 'button', className: 'btn btn-accent', onClick: () => actions.navigate('styles', '', { openDrawer: 'addStyleDrawer' }) }, '+ 添加新风格'),
    ),
  );

  // Pulse Tile 3: Tools Connectivity Stats
  const totalConnected = connectedBuiltins.length + allCustom.length;
  const tileTools = el(
    'article',
    { className: 'bento-tile' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '03 · 工具在线状态'),
      el('span', { className: totalConnected ? 'badge badge-ink' : 'badge' }, totalConnected ? '已连接外部工具' : '内置可用'),
    ),
    el('div', { className: 'bento-metric-num' }, `${totalConnected} 个`),
    el(
      'div',
      { className: 'chip-row' },
      ...(totalConnected
        ? [
            ...connectedBuiltins.slice(0, 4).map((t) => el('span', { className: 'chip chip-ok' }, localizeDesignTool(t).name)),
            ...allCustom.slice(0, 3).map((c) => el('span', { className: 'chip chip-ink' }, c.name)),
          ]
        : [el('span', { className: 'chip' }, '可直接用内置设计能力，或去工具页登记')]),
      unmatchedPlugins.length
        ? el('span', { className: 'chip chip-warn' }, `新发现 ${unmatchedPlugins.length} 个软件插件`)
        : null,
    ),
    el(
      'div',
      { className: 'tile-foot' },
      el('button', { type: 'button', className: 'btn btn-ink', onClick: () => actions.navigate('tools') }, '打开工具接入'),
    ),
  );

  // Spokesperson Tile 4: Dev Style & My Spokesperson
  const reportMap = { plain: '大白话汇报', balanced: '均衡汇报', technical: '技术术语' };
  const askMap = { brief: '最多 3 问先动手', thorough: '先全对齐再动手' };
  const learningBadge = learningMode === 'enabled' ? '学习已开' : (learningMode === 'declined' ? '静默模式' : '首次待询问');
  const firstRule = enabledGlobalHabits[0]?.rule || enabledProjectHabits[0]?.rule || '';
  const memLabel = memProv.mode === 'external' ? `外接 ${memProv.tool_name || memProv.tool_id}` : '内置本地记忆';
  const tileInteraction = el(
    'article',
    { className: 'bento-tile bento-tile-wide' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '04 · 开发风格与我的代言人'),
      el('span', { className: 'badge' }, `全局 ${enabledGlobalHabits.length} · 项目 ${enabledProjectHabits.length}`),
    ),
    el('p', { className: 'tile-strong' }, `${reportMap[prefs.report] || prefs.report} · ${askMap[prefs.ask] || prefs.ask}`),
    el(
      'div',
      { className: 'chip-row' },
      el('span', { className: `chip ${learningMode === 'enabled' ? 'chip-ok' : ''}` }, learningBadge),
      el('span', { className: `chip ${memProv.mode === 'external' ? 'chip-ink' : ''}` }, memLabel),
    ),
    el(
      'p',
      { className: 'tile-copy' },
      firstRule
        ? `优先复核习惯：${firstRule}`
        : '还没有启用的偏好规则；可前往「开发风格」按全局或当前项目添加，也可开启日常改稿自动学习。',
    ),
    el(
      'div',
      { className: 'tile-foot' },
      el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.navigate('interaction') }, '进入开发风格'),
    ),
  );

  // L2 Collapsed Bar: Panel Appearance & JSON Transfer
  const barExtra = el(
    'details',
    {
      className: 'panel-box disclosure-box bento-tile-bar-wrap',
      open: Boolean(state.openDrawers?.appearanceDrawer),
      onToggle: (e) => actions.setDrawerOpen('appearanceDrawer', e.target.open),
    },
    el('summary', { className: 'disclosure-summary' }, '更多设置：切换面板配色皮肤 / 导入导出风格档案'),
    el(
      'div',
      { className: 'disclosure-body' },
      el(
        'div',
        { className: 'quick-actions' },
        el(
          'div',
          { className: 'skin-switch', role: 'group', 'aria-label': '面板外观皮肤' },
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
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-outline',
            onClick: () => actions.navigate('styles', '', { openDrawer: 'bundleDrawer' }),
          },
          '打开风格导入 / 导出区',
        ),
      ),
    ),
  );

  return el(
    'section',
    { className: 'stack-view' },
    el('div', { className: 'bento-dashboard', 'aria-label': 'MAUS Studio 状态仪表盘' }, tileProject, tileStyles, tileTools, tileInteraction, barExtra),
  );
}
