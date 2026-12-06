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
    habits,
    custom_tools: customTools,
    design_tools: designTools = [],
    host_plugins: hostPlugins = [],
  } = state.data;

  const enabledHabits = (habits?.habits || []).filter((h) => h.enabled);
  const connectedBuiltins = designTools.filter((t) => (t.detected_via || []).length > 0);
  const allCustom = customTools?.tools || [];
  const unmatchedPlugins = hostPlugins.filter(
    (p) => !(p.matched_tool_ids || []).length && !allCustom.some((c) => c.id === p.id),
  );

  // Tile 1: Current Project Status & Next Step
  let projStatusBadge = '尚未选择目录';
  let projBadgeCls = 'badge';
  let projSummary = '填入项目文件夹路径即可查看保护状态；在项目里打开面板会自动带出。';
  let projCtaLabel = '查看或设置项目';

  if (project.loaded && project.sealed) {
    projStatusBadge = '已严格锁定（只读）';
    projBadgeCls = 'badge badge-warn';
    projSummary = '已开启防篡改锁定，面板不能直接改，需让助手走授权流程调整。';
    projCtaLabel = '查看项目规则';
  } else if (project.loaded && project.profile_exists) {
    const modCount = (project.modules || []).length;
    projStatusBadge = `${project.package_label || '标准'}档保护（已开 ${modCount} 项）`;
    projBadgeCls = 'badge badge-ink';
    projSummary = project.design_brief?.present
      ? '项目保护与设计要求已就绪，可以直接继续开发或做界面对比。'
      : '已开启基础保护，需要做前端时可顺手打开视觉检查。';
    projCtaLabel = '管理项目规则';
  } else if (project.loaded) {
    projStatusBadge = '未开启保护';
    projBadgeCls = 'badge badge-warn';
    projSummary = '目录已识别，还没有开启保护规则，点下方即可让助手一键建好。';
    projCtaLabel = '开启项目保护';
  }

  const repoDisplay = project.workspace_path
    ? project.workspace_path.split('/').filter(Boolean).slice(-2).join('/') || project.workspace_path
    : '未加载工作区';

  const tileProject = el(
    'article',
    { className: 'bento-tile bento-tile-wide' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '01 · 当前项目'),
      el('span', { className: projBadgeCls }, projStatusBadge),
    ),
    el('h2', { className: 'tile-title-lg' }, repoDisplay),
    el('p', { className: 'tile-copy' }, projSummary),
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

  // Tile 2: Real Tools & Host Plugins Detected
  const totalConnected = connectedBuiltins.length + allCustom.length;
  const tileTools = el(
    'article',
    { className: 'bento-tile bento-tile-wide' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '02 · 已连通工具'),
      el('span', { className: totalConnected ? 'badge badge-ink' : 'badge' }, totalConnected ? `可用 ${totalConnected} 个` : '内置模式可用'),
    ),
    el(
      'div',
      { className: 'chip-row' },
      ...(totalConnected
        ? [
            ...connectedBuiltins.map((t) => el('span', { className: 'chip chip-ok' }, localizeDesignTool(t).name)),
            ...allCustom.slice(0, 3).map((c) => el('span', { className: 'chip chip-ink' }, c.name)),
          ]
        : [el('span', { className: 'chip' }, '未检测到外部设计插件，可直接使用内置方案')]),
      unmatchedPlugins.length
        ? el('span', { className: 'chip' }, `另发现 ${unmatchedPlugins.length} 个软件内已装插件`)
        : null,
    ),
    el(
      'div',
      { className: 'tile-foot' },
      el('button', { type: 'button', className: 'btn btn-ink', onClick: () => actions.navigate('tools') }, '打开工具接入'),
    ),
  );

  // Tile 3: Style Library Quick Entry
  const samplePacks = packs.slice(0, 4);
  const personalCount = packs.filter((p) => p.source === 'personal').length;
  const tileStyles = el(
    'article',
    { className: 'bento-tile bento-tile-wide' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '03 · 界面风格库'),
      el('span', { className: 'badge' }, `共 ${packs.length} 套 · 自存 ${personalCount}`),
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
      el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.navigate('styles') }, '浏览与挑选风格'),
    ),
  );

  // Tile 4: Communication & Habits Summary
  const reportMap = { plain: '大白话汇报', balanced: '均衡汇报', technical: '技术术语' };
  const askMap = { brief: '最多 3 问先动手', thorough: '先全对齐再动手' };
  const tileInteraction = el(
    'article',
    { className: 'bento-tile bento-tile-wide' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '04 · 沟通方式与打回底线'),
      el('span', { className: 'badge' }, `${enabledHabits.length} 条启用`),
    ),
    el('p', { className: 'tile-strong' }, `${reportMap[prefs.report] || prefs.report} · ${askMap[prefs.ask] || prefs.ask}`),
    el(
      'p',
      { className: 'tile-copy' },
      enabledHabits[0] ? `首条底线：${enabledHabits[0].rule}` : '还没有设置个人返工底线，可前往一句添加。',
    ),
    el(
      'div',
      { className: 'tile-foot' },
      el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.navigate('interaction') }, '设置沟通与底线'),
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
    el('div', { className: 'bento-grid', 'aria-label': 'MAUS Studio 功能总览' }, tileProject, tileTools, tileStyles, tileInteraction),
    barExtra,
  );
}
