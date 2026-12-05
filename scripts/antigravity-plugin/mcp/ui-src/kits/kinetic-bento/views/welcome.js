import { CATEGORY_LABELS } from '../../../core/store.js';
import { el, safeSwatch } from '../dom.js';

function countModuleGroups(modules = []) {
  const mods = new Set(modules);
  const backend = ['delivery', 'review', 'structure', 'security:light', 'security:full'].filter((m) => mods.has(m)).length;
  const frontend = mods.has('ui') ? 1 : 0;
  const interaction = mods.has('prompt') ? 1 : 0;
  return { backend, frontend, interaction };
}

export function renderWelcomeView(state, actions) {
  const { project, packs, prefs, habits, custom_tools: customTools, design_tools: designTools } = state.data;
  const counts = countModuleGroups(project.modules || []);
  const enabledHabits = (habits.habits || []).filter((h) => h.enabled);
  const personalPacks = packs.filter((p) => p.source === 'personal');
  const connectedBuiltins = (designTools || []).filter((t) => (t.detected_via || []).length > 0);
  const allCustom = customTools.tools || [];

  const categorySummary = ['workbench', 'ledger', 'reading', 'landing'].map((cat) => {
    const n = packs.filter((p) => (p.tags?.category || []).includes(cat)).length;
    return `${CATEGORY_LABELS[cat] || cat} ${n}`;
  });

  // Tile A (Large 2x2): Active Project & 3-Module Breakdown
  const tileProject = el(
    'article',
    { className: 'bento-tile bento-tile-lg' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '01 · 当前项目与三组门禁'),
      el(
        'span',
        { className: `badge ${project.sealed ? 'badge-warn' : 'badge-ink'}` },
        project.sealed ? '严格封存 (只读)' : project.loaded ? `${project.package_label || '标准'}档` : '未加载仓库',
      ),
    ),
    el('h2', { className: 'tile-title-lg' }, project.workspace_path || '尚未选择项目路径'),
    el(
      'div',
      { className: 'module-trio' },
      el('div', { className: 'trio-cell' }, el('span', { className: 'trio-num' }, String(counts.backend)), el('span', { className: 'trio-label' }, '后端门禁')),
      el('div', { className: 'trio-cell' }, el('span', { className: 'trio-num' }, String(counts.frontend)), el('span', { className: 'trio-label' }, '前端模块')),
      el('div', { className: 'trio-cell' }, el('span', { className: 'trio-num' }, String(counts.interaction)), el('span', { className: 'trio-label' }, '提示与交互')),
    ),
    el(
      'div',
      { className: 'chip-row' },
      el('span', { className: `chip ${project.design_brief?.present ? 'chip-ok' : ''}` }, project.design_brief?.present ? '已有 brief.md' : '未建 brief.md'),
      el('span', { className: `chip ${project.frontend_pack?.present ? 'chip-ok' : ''}` }, project.frontend_pack?.present ? '已有 03-frontend-pack.md' : '未建 03-frontend-pack'),
    ),
    el(
      'div',
      { className: 'tile-foot' },
      el(
        'button',
        { type: 'button', className: 'btn btn-accent', onClick: () => actions.navigate('project') },
        '管理项目与门禁',
      ),
    ),
  );

  // Tile B (Medium): Style Library Snapshot
  const samplePacks = packs.slice(0, 4);
  const tileStyles = el(
    'article',
    { className: 'bento-tile bento-tile-wide' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '02 · 风格库与活标本'),
      el('span', { className: 'badge' }, `共 ${packs.length} 套 · 个人 ${personalPacks.length}`),
    ),
    el('p', { className: 'tile-copy' }, categorySummary.join(' / ')),
    el(
      'div',
      { className: 'mini-deck-strip' },
      ...samplePacks.map((p) =>
        el(
          'button',
          {
            type: 'button',
            className: 'mini-pack-chip',
            onClick: () => actions.navigate('styleDetail', p.id),
          },
          el('span', {
            className: 'swatch-dot',
            style: { backgroundColor: safeSwatch(p.tokens?.light?.['--ui-accent']) },
          }),
          el('span', {}, p.name),
        ),
      ),
    ),
    el(
      'div',
      { className: 'tile-foot' },
      el('button', { type: 'button', className: 'btn btn-ink', onClick: () => actions.navigate('styles') }, '打开风格库与抽卡'),
    ),
  );

  // Tile C: Interaction & Habits Pulse
  const reportMap = { plain: '大白话', balanced: '均衡', technical: '专业术语' };
  const askMap = { brief: '最多 3 问先动手', thorough: '先一次对齐再动手' };
  const tileInteraction = el(
    'article',
    { className: 'bento-tile' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '03 · 交互与打回底线'),
      el('span', { className: 'badge' }, `${enabledHabits.length} 条启用`),
    ),
    el('p', { className: 'tile-strong' }, `${reportMap[prefs.report] || prefs.report} · ${askMap[prefs.ask] || prefs.ask}`),
    el(
      'p',
      { className: 'tile-copy' },
      enabledHabits[0] ? `重点底线：${enabledHabits[0].rule}` : '尚未设定自动打回底线，可前往新增。',
    ),
    el(
      'div',
      { className: 'tile-foot' },
      el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.navigate('interaction') }, '编辑偏好与底线'),
    ),
  );

  // Tile D: Connected Tools Radar
  const tileTools = el(
    'article',
    { className: 'bento-tile' },
    el(
      'div',
      { className: 'tile-head' },
      el('span', { className: 'tile-kicker' }, '04 · 工具与接入'),
      el('span', { className: 'badge' }, `已接 ${connectedBuiltins.length} · 自定义 ${allCustom.length}`),
    ),
    el(
      'div',
      { className: 'chip-row' },
      ...(connectedBuiltins.length
        ? connectedBuiltins.map((t) => el('span', { className: 'chip chip-ok' }, t.name))
        : [el('span', { className: 'chip' }, '零外部工具兜底模式')]),
      ...allCustom.slice(0, 2).map((c) => el('span', { className: 'chip chip-ink' }, c.name)),
    ),
    el(
      'div',
      { className: 'tile-foot' },
      el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.navigate('tools') }, '工具快捷与插件槽'),
    ),
  );

  // Tile E: Utility Quick Bar
  const tileQuick = el(
    'article',
    { className: 'bento-tile bento-tile-bar' },
    el('span', { className: 'tile-kicker' }, '05 · 面板外观与套件模式'),
    el(
      'div',
      { className: 'quick-actions' },
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline',
          onClick: () => actions.setPreviewTheme(state.previewTheme === 'dark' ? 'light' : 'dark'),
        },
        state.previewTheme === 'dark' ? '切回亮色纸底' : '预览暗色炭墨',
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline',
          onClick: () => actions.navigate('styles'),
        },
        '导入 / 导出风格 JSON',
      ),
    ),
  );

  return el('section', { className: 'bento-grid', 'aria-label': 'MAUS Studio 总览入口' }, tileProject, tileStyles, tileInteraction, tileTools, tileQuick);
}
