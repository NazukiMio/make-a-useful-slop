import { CATEGORY_LABELS } from '../../../core/store.js';
import { localizePack } from '../copy-zh.js';
import { deliverAction, el, safeSwatch } from '../dom.js';

function buildMiniWireframe(pack) {
  const light = pack.tokens?.light || {};
  const bg = safeSwatch(light['--ui-bg'], '#f6f4ec');
  const surface = safeSwatch(light['--ui-surface'], '#ffffff');
  const muted = safeSwatch(light['--ui-surface-muted'], '#ebe6d7');
  const border = safeSwatch(light['--ui-border'], '#141413');
  const accent = safeSwatch(light['--ui-accent'], '#d9381e');
  const accentInk = safeSwatch(light['--ui-accent-contrast'], '#fffdf7');
  const isSingle = pack.layout_archetype === 'single-column-ledger';

  return el(
    'div',
    {
      className: 'mini-wireframe',
      'aria-hidden': 'true',
      style: { backgroundColor: bg, borderColor: border },
    },
    el(
      'div',
      { className: 'mw-topbar', style: { backgroundColor: surface, borderColor: border } },
      el('span', { className: 'mw-bar-dot', style: { backgroundColor: border } }),
      el('span', { className: 'mw-bar-dot', style: { backgroundColor: accent } }),
    ),
    el(
      'div',
      { className: `mw-body ${isSingle ? 'single' : ''}` },
      isSingle
        ? null
        : el(
            'div',
            { className: 'mw-side', style: { backgroundColor: muted, borderColor: border } },
            el('span', { className: 'mw-bar-dot', style: { backgroundColor: border } }),
            el('span', { className: 'mw-bar-dot', style: { backgroundColor: border } }),
          ),
      el(
        'div',
        { className: 'mw-main', style: { backgroundColor: surface, borderColor: border } },
        el('span', { className: 'mw-bar-dot', style: { backgroundColor: border } }),
        el('span', { className: 'mw-cta', style: { backgroundColor: accent, color: accentInk } }, '主操作'),
      ),
    ),
  );
}

export function renderStylesView(state, actions) {
  const { filteredPacks, categoryFilter, sourceFilter, searchQuery, draftPackIds, draftCount, diminishingReturnsNote, uiDrafts, openDrawers } = state;
  const allPacks = state.data.packs || [];

  const filterBar = el(
    'div',
    { className: 'panel-box filter-panel' },
    el(
      'div',
      { className: 'filter-row' },
      el(
        'div',
        { className: 'chip-group', role: 'group', 'aria-label': '按用途筛选' },
        ...Object.entries(CATEGORY_LABELS).map(([key, label]) =>
          el(
            'button',
            {
              type: 'button',
              className: `filter-chip ${categoryFilter === key ? 'active' : ''}`,
              onClick: () => actions.setCategoryFilter(key),
            },
            label,
          ),
        ),
      ),
      el(
        'div',
        { className: 'chip-group', role: 'group', 'aria-label': '按来源筛选' },
        ...[
          ['all', '全部来源'],
          ['builtin', '内置原型'],
          ['personal', '个人收藏'],
        ].map(([key, label]) =>
          el(
            'button',
            {
              type: 'button',
              className: `filter-chip ${sourceFilter === key ? 'active' : ''}`,
              onClick: () => actions.setSourceFilter(key),
            },
            label,
          ),
        ),
      ),
    ),
    el(
      'div',
      { className: 'search-row' },
      el('input', {
        type: 'search',
        className: 'input-field',
        'data-focus-key': 'styles-search',
        placeholder: '输入风格名或用途关键词搜索…',
        value: searchQuery,
        'aria-label': '搜索界面风格',
        onInput: (e) => actions.setSearchQuery(e.target.value),
      }),
      (categoryFilter !== 'all' || sourceFilter !== 'all' || searchQuery)
        ? el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.resetFilters() }, '重置')
        : null,
    ),
  );

  const cards = filteredPacks.length
    ? filteredPacks.map((pack) => {
        const packKey = `${pack.source || 'builtin'}:${pack.id}`;
        const isChecked = draftPackIds.includes(packKey) || (pack.source === 'builtin' && draftPackIds.includes(pack.id));
        const cats = (pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c);
        const zh = localizePack(pack);
        return el(
          'article',
          { className: `style-card ${isChecked ? 'selected' : ''}` },
          buildMiniWireframe(pack),
          el(
            'div',
            { className: 'style-card-body' },
            el(
              'div',
              { className: 'card-head-row' },
              el('h3', { className: 'card-title' }, zh.subtitle),
              el('span', { className: 'badge' }, pack.mode === 'creative' ? '视觉张力' : '秩序稳健'),
            ),
            el('p', { className: 'card-summary' }, zh.summary),
            el(
              'div',
              { className: 'chip-row' },
              el('span', { className: 'chip' }, pack.source === 'personal' ? '个人收藏' : '官方内置'),
              ...cats.map((c) => el('span', { className: 'chip chip-ink' }, c)),
              el('span', { className: `chip ${pack.contrast_ok ? 'chip-ok' : 'chip-warn'}` }, pack.contrast_ok ? '对比度清晰' : '对比度偏低'),
            ),
            zh.notFor.length
              ? el('p', { className: 'not-for-note' }, `慎用：${zh.notFor.join('、')}`)
              : null,
            el(
              'div',
              { className: 'card-actions' },
              el(
                'label',
                { className: 'draft-check' },
                el('input', {
                  type: 'checkbox',
                  checked: isChecked,
                  onChange: () => actions.toggleDraftPack(packKey),
                }),
                el('span', {}, isChecked ? '已选入对比' : '选入生成对比'),
              ),
              el(
                'button',
                {
                  type: 'button',
                  className: 'btn btn-ink',
                  onClick: () => actions.navigate('styleDetail', packKey),
                },
                '查看详情',
              ),
            ),
          ),
        );
      })
    : [
        el(
          'div',
          { className: 'panel-box empty-state' },
          el('p', {}, '当前筛选条件下没有匹配的风格方案。'),
          el('button', { type: 'button', className: 'btn btn-accent', onClick: () => actions.resetFilters() }, '查看全部风格'),
        ),
      ];

  const chosenNames = draftPackIds.map((k) => {
    const hasSrc = k.includes(':');
    const src = hasSrc ? k.split(':', 2)[0] : 'builtin';
    const cleanId = hasSrc ? k.split(':', 2)[1] : k;
    const found = allPacks.find((p) => (p.source || 'builtin') === src && p.id === cleanId)
      || allPacks.find((p) => p.id === cleanId);
    const srcLabel = src === 'personal' ? '个人收藏' : '官方内置';
    return found ? `${localizePack(found).subtitle}(${srcLabel}:${found.id})` : cleanId;
  });
  const chosenDesc = chosenNames.length
    ? chosenNames.join('、')
    : '请按项目用途搭配结构不同的风格';
  const draftPrompt = `请使用我选中的风格 [${chosenDesc}]，为当前项目分别生成 ${draftCount} 套布局不同的界面初稿，并汇总到可批注的对比画板里供我挑选。`;

  const launcher = el(
    'div',
    { className: 'panel-box launcher-bar' },
    el(
      'div',
      { className: 'launcher-main' },
      el('strong', {}, `方案对比生成（已选 ${chosenNames.length} 套）`),
      el(
        'div',
        { className: 'count-group', role: 'group', 'aria-label': '生成数量' },
        ...[3, 5].map((n) =>
          el(
            'button',
            {
              type: 'button',
              className: `filter-chip ${draftCount === n ? 'active' : ''}`,
              onClick: () => actions.setDraftCount(n),
            },
            `${n} 套`,
          ),
        ),
        el('input', {
          type: 'number',
          min: 1,
          max: 30,
          className: 'input-num',
          'data-focus-key': 'draft-count',
          value: draftCount,
          'aria-label': '自定义生成数量',
          onInput: (e) => actions.setDraftCount(e.target.value),
        }),
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-accent',
          onClick: () => deliverAction(draftPrompt, `生成 ${draftCount} 套对比初稿指令`, actions),
        },
        `让助手生成 ${draftCount} 套方案`,
      ),
    ),
    diminishingReturnsNote ? el('p', { className: 'warn-inline' }, diminishingReturnsNote) : null,
  );

  // L2: Export & Import Bundle Drawer
  let importInputEl;
  let exportSelectEl;
  const bundleDrawer = el(
    'details',
    {
      className: 'panel-box disclosure-box',
      'data-scroll-target': 'bundle-drawer',
      open: Boolean(openDrawers?.bundleDrawer),
      onToggle: (e) => actions.setDrawerOpen('bundleDrawer', e.target.open),
    },
    el('summary', { className: 'disclosure-summary' }, '导入或导出风格档案'),
    el(
      'div',
      { className: 'disclosure-body' },
      allPacks.length
        ? el(
            'div',
            { className: 'inline-add-row' },
            (exportSelectEl = el(
              'select',
              {
                className: 'input-field',
                'aria-label': '选择要导出的风格档案',
                value: state.lastExportPackKey || `${allPacks[0].source}:${allPacks[0].id}`,
              },
              ...allPacks.map((p) => {
                const k = `${p.source}:${p.id}`;
                return el(
                  'option',
                  { value: k, selected: state.lastExportPackKey ? state.lastExportPackKey === k : false },
                  `${localizePack(p).subtitle}（${p.source === 'personal' ? '个人收藏' : '官方内置'}）`,
                );
              }),
            )),
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: async () => {
                  const [src, pid] = String(exportSelectEl.value || '').split(':');
                  if (pid) await actions.exportPackBundle(pid, src || 'builtin');
                },
              },
              '导出选中风格到下方',
            ),
          )
        : null,
      (importInputEl = el('textarea', {
        className: 'textarea-code',
        'data-focus-key': 'bundle-import',
        rows: 5,
        placeholder: '把导出的风格档案内容粘贴到这里…',
        value: uiDrafts?.bundleImport ?? '',
        onInput: (e) => actions.setUiDraft('bundleImport', e.target.value),
      })),
      el(
        'div',
        { className: 'btn-row' },
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-ink',
            onClick: () => {
              const raw = importInputEl.value;
              if (!raw.trim()) {
                actions.reportValidationError('请先粘贴风格档案内容再导入。');
                return;
              }
              actions.importPackBundle(raw);
            },
          },
          '校验并存入个人风格库',
        ),
        (uiDrafts?.bundleImport || '').trim()
          ? el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: () => deliverAction(importInputEl.value, '导出的风格档案内容', actions),
              },
              '复制当前导出内容',
            )
          : null,
      ),
    ),
  );

  return el(
    'section',
    { className: 'stack-view' },
    filterBar,
    el('div', { className: 'styles-grid' }, ...cards),
    launcher,
    bundleDrawer,
  );
}
